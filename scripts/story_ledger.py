#!/usr/bin/env python3
"""Multilingual Event Clustering & Git-Native Past-Issue Memory.

Why Git-Native Memory?
  Because you work across both Mac (development/manual runs) and Ubuntu (24/7 cron),
  relying only on a local binary SQLite file causes sync headaches.
  This module reads previously committed `reports/*/*/meta.json` files directly from
  your Git repository so every machine automatically knows what stories were covered
  in past issues—zero database syncing needed!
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
REPORTS_DIR = ROOT / "reports"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CACHE_DIR / "seen_local.db"

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "after",
    "amid", "says", "said", "will", "new", "more", "than", "malaysia", "malaysian",
    "news", "report", "update", "today", "year", "years", "week", "weekly",
}


def tokenize_multilingual(text: str) -> Set[str]:
    """Extracts Latin words/numbers AND Chinese character bigrams so CJK headlines never break."""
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
    """Groups articles covering the same event across outlets into single enriched clusters."""
    clusters: List[Dict] = []
    cluster_tokens: List[Set[str]] = []

    ordered = sorted(
        articles,
        key=lambda x: (x.get("weight", 3), x.get("epoch", 0)),
        reverse=True,
    )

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
            clusters.append(
                {
                    **art,
                    "all_sources": [art["source"]],
                    "alt_headlines": [],
                }
            )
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


def record_and_filter_seen(articles: List[Dict], lookback_hours: float = 14.0) -> Tuple[List[Dict], int]:
    """Optional local URL deduplication within `lookback_hours` (stored in disposable cache/)."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_articles (
            url_hash TEXT PRIMARY KEY,
            title TEXT,
            first_seen_ts REAL
        )
        """
    )
    now = time.time()
    cutoff = now - lookback_hours * 3600
    prev_hashes = {
        r[0]
        for r in conn.execute("SELECT url_hash FROM seen_articles WHERE first_seen_ts >= ?", (cutoff,)).fetchall()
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
        # Keep local DB tiny automatically (prune >30 days)
        conn.execute("DELETE FROM seen_articles WHERE first_seen_ts < ?", (now - 30 * 86400,))
        conn.commit()
    conn.close()
    return fresh, skipped


def load_git_published_history(limit: int = 8) -> List[Dict]:
    """Reads recent published `meta.json` files committed in `reports/` for cross-machine memory."""
    history: List[Dict] = []
    if not REPORTS_DIR.exists():
        return history

    meta_files = sorted(REPORTS_DIR.glob("*/*/meta.json"), reverse=True)
    for mf in meta_files[:limit]:
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
            history.append(
                {
                    "issue_id": data.get("issue_id", mf.parent.name),
                    "mode": data.get("mode", mf.parent.parent.name),
                    "date": data.get("date", ""),
                    "title_en": data.get("title_en", ""),
                    "title_zh": data.get("title_zh", ""),
                    "tags": data.get("tags", []),
                    "covered_topics": data.get("covered_topics", []),
                }
            )
        except Exception:
            continue
    return history
