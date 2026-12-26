#!/usr/bin/env python3
"""Multilingual Event Clustering & Git-Native Past-Article Memory.

Reads `docs/index.json` directly from Git to determine:
  1. The next sequential article number (`001`, `002`, `003`...)
  2. Recent published headlines & tags across machines (Mac <-> Ubuntu) without syncing any `.db` file!
"""
import hashlib
import json
import pathlib
import re
import sqlite3
import time
from typing import Dict, List, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
DOCS_DIR = ROOT / "docs"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CACHE_DIR / "seen_local.db"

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


def url_digest(url: str, title: str = "") -> str:
    clean_u = re.sub(r"[?&]utm_[^&]+", "", (url or "").strip())
    seed = clean_u if clean_u and "news.google.com" not in clean_u else f"{clean_u}|{title}"
    return hashlib.sha1(seed.encode("utf-8", "ignore")).hexdigest()[:20]


def record_and_filter_seen(articles: List[Dict], lookback_hours: float = 16.0) -> Tuple[List[Dict], int]:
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
