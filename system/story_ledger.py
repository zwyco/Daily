#!/usr/bin/env python3
"""Multilingual Event Clustering, Published-Edition Memory & Active Story Thread Tracker.

Solves two classic daily-newspaper blind spots:
  1. Never drops stories just because a prior fetch saw them without publishing them —
     deduplication checks URLs actually published in the last N days' `docs/*.md` files.
  2. Computes a dynamic rolling coverage window anchored to `docs/index.json`'s
     `updated_at` timestamp (+12h overlap buffer) and tracks `system/active_threads.json`
     so breaking news arriving 1 hour after publication or developing over multiple days
     (e.g. bank cyberattacks, cabinet reshuffles, monsoon floods) is NEVER missed.
"""
import datetime
import hashlib
import json
import pathlib
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
SYSTEM_DIR = ROOT / "system"
CACHE_DIR = ROOT / "cache"
DOCS_DIR = ROOT / "docs"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CACHE_DIR / "seen_local.db"
ACTIVE_THREADS_PATH = SYSTEM_DIR / "active_threads.json"
MYT = datetime.timezone(datetime.timedelta(hours=8))

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "after",
    "amid", "says", "said", "will", "new", "more", "than", "malaysia", "malaysian",
    "news", "report", "update", "today", "year", "years", "week", "daily",
}


def tokenize_multilingual(text: str) -> Set[str]:
    text = (text or "").lower()
    tokens: Set[str] = set()
    for w in re.findall(r"[a-z0-9]{2,}", text):
        if w not in STOPWORDS:
            tokens.add(w)
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for i in range(len(run) - 1):
            tokens.add(run[i : i + 2])
    return tokens


def jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / float(len(a | b)) if inter else 0.0


def cluster_articles(articles: List[Dict], sim_threshold: float = 0.36) -> List[Dict]:
    clusters: List[Dict] = []
    cluster_tokens: List[Set[str]] = []

    ordered = sorted(articles, key=lambda x: (x.get("weight", 3), x.get("epoch", 0)), reverse=True)
    for art in ordered:
        toks = tokenize_multilingual(art.get("title", ""))
        matched_idx = -1
        best_sim = 0.0
        for idx, ctoks in enumerate(cluster_tokens):
            sim = jaccard(toks, ctoks)
            if sim >= sim_threshold and sim > best_sim:
                best_sim = sim
                matched_idx = idx

        if matched_idx >= 0:
            c = clusters[matched_idx]
            if art["source"] not in c["all_sources"]:
                c["all_sources"].append(art["source"])
                c["alt_headlines"].append(f"{art['source']}: {art['title']}")
            if not c.get("full_text") and art.get("full_text"):
                c["full_text"] = art["full_text"]
            cluster_tokens[matched_idx] |= toks
        else:
            clusters.append({**art, "all_sources": [art["source"]], "alt_headlines": []})
            cluster_tokens.append(set(toks))

    for c in clusters:
        c["multi_source_count"] = len(c["all_sources"])
        c["rank_score"] = round(c.get("weight", 3) * 2.0 + (c["multi_source_count"] - 1) * 2.5, 2)

    clusters.sort(key=lambda c: (c["rank_score"], c.get("epoch", 0)), reverse=True)
    return clusters


def normalize_url(url: str) -> str:
    clean = re.sub(r"[?&](?:utm_[^&]+|fbclid=[^&]+|gclid=[^&]+)", "", (url or "").strip())
    return clean.rstrip("/").lower()


def url_digest(url: str, title: str = "") -> str:
    clean_u = normalize_url(url)
    seed = clean_u if clean_u and "news.google.com" not in clean_u else f"{clean_u}|{title}"
    return hashlib.sha1(seed.encode("utf-8", "ignore")).hexdigest()[:20]


def extract_published_memory(days: int = 3) -> Dict[str, Any]:
    """Reads `docs/index.json` + the last `days` EN editions to build ground-truth published memory."""
    idx_path = DOCS_DIR / "index.json"
    last_published_at: Optional[str] = None
    edition_ids: List[str] = []

    if idx_path.exists():
        try:
            idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
            last_published_at = idx_data.get("updated_at")
            for item in idx_data.get("articles", [])[:days]:
                if item.get("id"):
                    edition_ids.append(str(item["id"]))
        except Exception:
            pass

    if not edition_ids:
        edition_ids = [f.name[:-6] for f in sorted(DOCS_DIR.glob("*-en.md"), reverse=True)[:days]]

    published_urls: Set[str] = set()
    recent_headlines: List[str] = []

    for ed_id in edition_ids:
        en_file = DOCS_DIR / f"{ed_id}-en.md"
        if not en_file.exists():
            continue
        text = en_file.read_text(encoding="utf-8")
        # Extract published_at from frontmatter of latest edition if present
        if ed_id == edition_ids[0]:
            m_pub = re.search(r'^published_at:\s*"?([^"\n]+)"?', text, re.MULTILINE)
            if m_pub:
                last_published_at = m_pub.group(1).strip()

        for label, u in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", text):
            nu = normalize_url(u)
            if nu:
                published_urls.add(nu)
        # Extract numbered & feature headlines
        for m in re.finditer(r"^(?:###\s+|\d+\.\s+\*\*\[?)([^\]\n*]{12,140})", text, re.MULTILINE):
            h = re.sub(r"^[\d.#\s🔥🔄⚡]+", "", m.group(1)).strip()
            if h:
                recent_headlines.append(f"[{ed_id}] {h}")

    return {
        "last_published_at": last_published_at,
        "edition_ids": edition_ids,
        "published_urls": published_urls,
        "recent_headlines": recent_headlines,
    }


def compute_rolling_window_hours(
    last_published_at: Optional[str],
    min_hours: int = 42,
    max_hours: int = 72,
    overlap_hours: int = 12,
) -> int:
    """Computes lookback window from last published timestamp + overlap buffer so post-publish news never falls into a gap."""
    if not last_published_at:
        return min_hours
    try:
        dt_last = datetime.datetime.fromisoformat(last_published_at.replace("Z", "+00:00"))
        if dt_last.tzinfo is None:
            dt_last = dt_last.replace(tzinfo=MYT)
        now_myt = datetime.datetime.now(MYT)
        elapsed_h = max(0.0, (now_myt - dt_last).total_seconds() / 3600.0)
        needed = int(elapsed_h + overlap_hours + 0.999)
        return max(min_hours, min(max_hours, needed))
    except Exception:
        return min_hours


def filter_against_published(articles: List[Dict], published_urls: Set[str]) -> Tuple[List[Dict], int]:
    """Filters ONLY exact URLs already published in recent editions (never hides unpublished stories!)."""
    fresh: List[Dict] = []
    skipped = 0
    seen_in_batch: Set[str] = set()
    for art in articles:
        nu = normalize_url(art.get("url", ""))
        if nu and nu in published_urls:
            skipped += 1
            continue
        uh = url_digest(art.get("url", ""), art.get("title", ""))
        if uh in seen_in_batch:
            skipped += 1
            continue
        seen_in_batch.add(uh)
        fresh.append(art)
    return fresh, skipped


def load_active_threads(only_active: bool = True) -> List[Dict[str, Any]]:
    """Loads tracked multi-day developing stories from `system/active_threads.json`."""
    if not ACTIVE_THREADS_PATH.exists():
        return []
    try:
        data = json.loads(ACTIVE_THREADS_PATH.read_text(encoding="utf-8"))
        threads = data.get("threads", []) if isinstance(data, dict) else []
        if only_active:
            return [t for t in threads if str(t.get("status", "active")).lower() == "active"]
        return threads
    except Exception:
        return []


def record_and_filter_seen(articles: List[Dict], lookback_hours: float = 16.0) -> Tuple[List[Dict], int]:
    """Legacy helper retained for backward compatibility; prefer `filter_against_published()`."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("CREATE TABLE IF NOT EXISTS seen_articles (url_hash TEXT PRIMARY KEY, title TEXT, first_seen_ts REAL)")
    now = time.time()
    cutoff = now - lookback_hours * 3600
    prev_hashes = {
        r[0] for r in conn.execute("SELECT url_hash FROM seen_articles WHERE first_seen_ts >= ?", (cutoff,)).fetchall()
    }

    fresh: List[Dict] = []
    skipped = 0
    to_insert = []
    for art in articles:
        uh = url_digest(art.get("url", ""), art.get("title", ""))
        if uh in prev_hashes:
            skipped += 1
            continue
        prev_hashes.add(uh)
        fresh.append(art)
        to_insert.append((uh, art.get("title", ""), now))

    if to_insert:
        conn.executemany("INSERT OR IGNORE INTO seen_articles VALUES (?, ?, ?)", to_insert)
        conn.execute("DELETE FROM seen_articles WHERE first_seen_ts < ?", (now - 30 * 86400,))
        conn.commit()
    conn.close()
    return fresh, skipped


def load_git_published_history(limit: int = 10) -> Tuple[List[Dict], str]:
    """Reads `docs/index.json` (or `docs/*-en.md`) to return recent articles & next `#NNN` number."""
    idx_path = DOCS_DIR / "index.json"
    max_num = 0
    history: List[Dict] = []

    if idx_path.exists():
        try:
            data = json.loads(idx_path.read_text(encoding="utf-8"))
            for item in data.get("articles", [])[:limit]:
                history.append(item)
            for item in data.get("articles", []):
                n = str(item.get("article_num", ""))
                if n.isdigit():
                    max_num = max(max_num, int(n))
        except Exception:
            pass

    for f in DOCS_DIR.glob("*-en.md"):
        m = re.match(r"^(\d{3,})-", f.name)
        if m:
            max_num = max(max_num, int(m.group(1)))

    next_num_str = f"{max_num + 1:03d}"
    return history, next_num_str
