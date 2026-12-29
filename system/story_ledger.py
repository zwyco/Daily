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

CRISIS_KEYWORDS = (
    "cyberattack", "cyber attack", "ransomware", "data breach", "breach", "outage",
    "disruption", "hacked", "hacker", "unauthorized", "unauthorised", "scam",
    "cabinet reshuffle", "reshuffle", "resigns", "sacked", "dropped from cabinet",
    "emergency", "earthquake", "tsunami", "landslide", "evacuees", "floods", "banjir",
    "wildfire", "bushfire", "plane crash", "crash", "explosion", "killed", "death toll",
    "arrested", "charged", "remanded", "macc", "sprm", "bnm", "opr", "mas", "bank negara",
    "tariff", "sanctions", "airstrike", "ceasefire", "war", "maybank", "cimb", "duitnow",
    "klia", "lrt breakdown", "water cut", "网络攻击", "黑客", "骇客", "勒索软件",
    "资料外泄", "外泄", "瘫痪", "故障", "盗提", "内阁改组", "辞职", "水灾", "灾黎",
    "地震", "土崩", "林火", "失火", "坠机", "身亡", "罹难", "逮捕", "提控", "反贪会",
    "国家银行", "隔夜政策利率", "关税", "制裁", "空袭", "停火", "马银行", "断水",
)


def parse_iso_epoch(ts: Optional[str]) -> Optional[float]:
    if not ts:
        return None
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=MYT)
        return dt.timestamp()
    except Exception:
        return None


_ASCII_CRISIS_PATTERNS = [
    (kw, re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE))
    for kw in CRISIS_KEYWORDS
    if kw.isascii()
]
_CJK_CRISIS_KEYWORDS = [kw for kw in CRISIS_KEYWORDS if not kw.isascii()]


def detect_crisis_terms(text: str) -> List[str]:
    raw = text or ""
    hits: List[str] = []
    for kw, pat in _ASCII_CRISIS_PATTERNS:
        if pat.search(raw) and kw not in hits:
            hits.append(kw)
    for kw in _CJK_CRISIS_KEYWORDS:
        if kw in raw and kw not in hits:
            hits.append(kw)
    return hits[:4]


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


def cluster_articles(
    articles: List[Dict],
    sim_threshold: float = 0.36,
    last_published_epoch: Optional[float] = None,
) -> List[Dict]:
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
            if art.get("epoch", 0) > c.get("epoch", 0):
                c["epoch"] = art["epoch"]
                c["published_myt"] = art.get("published_myt", c.get("published_myt"))
            # Prefer a direct publisher URL over a Google News redirect when available
            if "news.google.com" in (c.get("url") or "") and art.get("url") and "news.google.com" not in art["url"]:
                c["url"] = art["url"]
            if not c.get("full_text") and art.get("full_text"):
                c["full_text"] = art["full_text"]
            cluster_tokens[matched_idx] |= toks
        else:
            clusters.append({**art, "all_sources": [art["source"]], "alt_headlines": []})
            cluster_tokens.append(set(toks))

    for c in clusters:
        c["multi_source_count"] = len(c["all_sources"])
        is_post = bool(
            last_published_epoch is not None
            and c.get("has_pubdate", True)
            and c.get("epoch", 0) >= last_published_epoch
        )
        c["is_post_publish"] = is_post
        is_academic_feed = "nber" in (c.get("feed_label") or "").lower()
        crisis_terms = [] if is_academic_feed else detect_crisis_terms(f"{c.get('title', '')} {c.get('snippet', '')}")
        c["crisis_terms"] = crisis_terms
        base_score = c.get("weight", 3) * 2.0 + (c["multi_source_count"] - 1) * 2.5
        post_bonus = 3.5 if is_post else 0.0
        crisis_bonus = 4.0 if crisis_terms else 0.0
        c["rank_score"] = round(base_score + post_bonus + crisis_bonus, 2)

    clusters.sort(key=lambda c: (c["rank_score"], c.get("epoch", 0)), reverse=True)
    return clusters


def build_post_publish_spotlight(
    clustered_by_domain: Dict[str, List[Dict]],
    limit: int = 16,
) -> List[Dict]:
    """Extracts the highest-impact post-publish & crisis clusters across all desks."""
    candidates: List[Dict] = []
    seen_titles: Set[str] = set()
    for dom, clist in clustered_by_domain.items():
        if dom == "desk7_deals_promos":
            continue
        for c in clist:
            if "nber" in (c.get("feed_label") or "").lower():
                continue
            if c.get("is_post_publish") or c.get("crisis_terms") or c.get("multi_source_count", 1) >= 3:
                key = (c.get("title") or "").strip().lower()[:60]
                if key in seen_titles:
                    continue
                seen_titles.add(key)
                candidates.append(c)
    candidates.sort(
        key=lambda c: (
            1 if (c.get("is_post_publish") and c.get("crisis_terms")) else 0,
            1 if c.get("is_post_publish") else 0,
            c.get("rank_score", 0),
            c.get("epoch", 0),
        ),
        reverse=True,
    )
    return candidates[:limit]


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
