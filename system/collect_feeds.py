#!/usr/bin/env python3
"""Config-Driven All-Field Malaysia News, Market & Academic Collector (V3).

Supports both modes configured in `config.json`:
  - `python3 scripts/collect_feeds.py weekly`  (Default: 7-day / 168h deep-dive window)
  - `python3 scripts/collect_feeds.py daily`   (On-demand: 36h rapid pulse window)

Outputs `cache/latest_collected.json` ready for separate English (`en.md`) and
Chinese (`zh.md`) report synthesis.
"""
import concurrent.futures
import datetime
import email.utils
import json
import os
import pathlib
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple


GNEWS_SEM = threading.Semaphore(4)


def _build_ssl_context() -> ssl.SSLContext:
    """Resolves a working CA bundle on macOS (Python.org builds lack bundled certs) and Linux."""
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    for ca_path in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
        if os.path.exists(ca_path):
            return ssl.create_default_context(cafile=ca_path)
    return ssl.create_default_context()


SSL_CTX = _build_ssl_context()

try:
    import lxml.etree as LXML_ET
    import lxml.html
    HAS_LXML = True
except ImportError:
    LXML_ET = None
    HAS_LXML = False

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from paper_lookup import fetch_hf_daily_papers, search_arxiv
from sources_catalog import build_feeds, gnews, gnews_zh
from story_ledger import (
    build_post_publish_spotlight,
    cluster_articles,
    compute_rolling_window_hours,
    extract_published_memory,
    filter_against_published,
    load_active_threads,
    load_git_published_history,
    parse_iso_epoch,
)

CACHE_DIR = ROOT / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

MYT = datetime.timezone(datetime.timedelta(hours=8))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"


def load_config() -> Dict:
    cfg_path = HERE / "config.json"
    if cfg_path.exists():
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    return {"default_mode": "weekly", "modes": {"weekly": {"window_hours": 168}, "daily": {"window_hours": 36}}}


def http_get(url: str, timeout: int = 14) -> bytes:
    headers = {
        "User-Agent": UA if "reddit.com" not in url else "MalaysianNewsReader/3.0 (Educational Research)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, application/json, text/html, */*",
    }
    is_gnews = "news.google.com" in url
    attempts = 2 if is_gnews else 1
    for attempt in range(attempts):
        try:
            if is_gnews:
                with GNEWS_SEM:
                    req = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                        return r.read()
            else:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                    return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt + 1 < attempts:
                time.sleep(1.5)
                continue
            raise
    raise RuntimeError(f"Unreachable fetch failure for {url}")


def clean_html_snippet(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    for k, v in (("&nbsp;", " "), ("&amp;", "&"), ("&quot;", '"'), ("&#39;", "'"), ("&lt;", "<"), ("&gt;", ">")):
        txt = txt.replace(k, v)
    return re.sub(r"\s+", " ", txt).strip()


def strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_pubdate(raw: Optional[str]) -> Optional[datetime.datetime]:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def parse_feed_xml(data: bytes, domain: str, label: str, weight: int, cutoff_epoch: float) -> List[Dict]:
    cleaned = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", data).lstrip()
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError:
        if LXML_ET is not None:
            root = LXML_ET.fromstring(cleaned, parser=LXML_ET.XMLParser(recover=True))
        else:
            raise
    items: List[Dict] = []

    for node in root.iter():
        if not isinstance(node.tag, str) or strip_ns(node.tag) not in ("item", "entry"):
            continue
        title, link, pub, desc, src_override = "", "", "", "", ""
        for ch in node:
            if not isinstance(ch.tag, str):
                continue
            ct = strip_ns(ch.tag)
            ctxt = (ch.text or "").strip()
            if ct == "title" and not title:
                title = clean_html_snippet(ctxt)
            elif ct == "link":
                href = ch.attrib.get("href", "").strip()
                rel = ch.attrib.get("rel", "alternate")
                if href and (rel == "alternate" or not link):
                    link = href
                elif ctxt.startswith("http") and not link:
                    link = ctxt
            elif ct in ("pubDate", "published", "updated", "date") and not pub:
                pub = ctxt
            elif ct in ("description", "summary", "content", "encoded") and len(ctxt) > len(desc):
                desc = clean_html_snippet(ctxt)
            elif ct == "source" and ctxt:
                src_override = clean_html_snippet(ctxt)

        if not title:
            continue
        dt = parse_pubdate(pub)
        epoch = dt.timestamp() if dt else time.time()
        if dt and epoch < cutoff_epoch:
            continue

        final_src = src_override or label
        if " - " in title and ("news.google.com" in link or not src_override):
            head, tail = title.rsplit(" - ", 1)
            if 2 <= len(tail) <= 38:
                title = head.strip()
                if not src_override:
                    final_src = tail.strip()

        items.append(
            {
                "domain": domain,
                "source": final_src,
                "feed_label": label,
                "weight": weight,
                "title": title,
                "url": link,
                "snippet": desc[:420],
                "epoch": epoch,
                "has_pubdate": bool(dt),
                "published_myt": datetime.datetime.fromtimestamp(epoch, MYT).strftime("%Y-%m-%d %H:%M") if dt else "undated",
            }
        )
    return items


def fetch_single_feed(entry: Tuple[str, str, str, int], cutoff_epoch: float) -> Tuple[List[Dict], Optional[str]]:
    domain, label, url, weight = entry
    try:
        raw = http_get(url, timeout=14)
        return parse_feed_xml(raw, domain, label, weight, cutoff_epoch), None
    except Exception as exc:
        return [], f"{label}: {type(exc).__name__} ({exc})"


def fetch_market_snapshot(tickers: List[List[str]], mode: str = "weekly") -> List[Dict]:
    """Pulls live price, 1-day change, and 5-day (weekly) change from Yahoo Finance."""
    range_q = "10d" if mode == "weekly" else "5d"

    def _one(pair: List[str]) -> Optional[Dict]:
        name, sym = pair[0], pair[1]
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval=1d&range={range_q}"
        try:
            data = json.loads(http_get(url, timeout=10).decode("utf-8", "replace"))
            res = ((data.get("chart") or {}).get("result") or [None])[0]
            if not res:
                return None
            meta = res.get("meta") or {}
            closes = [
                c
                for c in (((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [])
                if c is not None
            ]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            if price is None:
                return None
            prev_1d = closes[-2] if len(closes) >= 2 else meta.get("chartPreviousClose")
            prev_wk = closes[0] if len(closes) >= 3 else prev_1d

            chg_1d = ((price - prev_1d) / prev_1d * 100.0) if prev_1d else 0.0
            chg_wk = ((price - prev_wk) / prev_wk * 100.0) if prev_wk else chg_1d
            primary_chg = chg_wk if mode == "weekly" else chg_1d

            fmt = f"{price:,.4f}" if "MYR" in name else (f"{price:,.2f}" if price < 10000 else f"{price:,.0f}")
            return {
                "name": name,
                "symbol": sym,
                "price": fmt,
                "change": f"{'+' if primary_chg >= 0 else ''}{primary_chg:.2f}%",
                "change_period": "7d" if mode == "weekly" else "1d",
                "change_1d": f"{'+' if chg_1d >= 0 else ''}{chg_1d:.2f}%",
                "change_weekly": f"{'+' if chg_wk >= 0 else ''}{chg_wk:.2f}%",
            }
        except Exception:
            return None

    out = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(_one, tickers):
            if r:
                out.append(r)
    return out


def fetch_hackernews_top(min_points: int = 150, hours: int = 168) -> List[Dict]:
    cutoff = int(time.time() - hours * 3600)
    url = (
        f"https://hn.algolia.com/api/v1/search_by_date?tags=story"
        f"&numericFilters=points>{min_points},created_at_i>{cutoff}&hitsPerPage=12"
    )
    out = []
    try:
        data = json.loads(http_get(url, timeout=12).decode("utf-8", "replace"))
        for h in data.get("hits", []):
            title = (h.get("title") or "").strip()
            if not title:
                continue
            pts = h.get("points", 0)
            cmts = h.get("num_comments", 0)
            u = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
            ep = float(h.get("created_at_i") or time.time())
            out.append(
                {
                    "domain": "desk5_tech_ai_sci",
                    "source": f"Hacker News ({pts} pts)",
                    "feed_label": "Hacker News",
                    "weight": 5,
                    "title": title,
                    "url": u,
                    "snippet": f"HN Engineering Signal: {pts} upvotes, {cmts} practitioner comments.",
                    "epoch": ep,
                    "published_myt": datetime.datetime.fromtimestamp(ep, MYT).strftime("%Y-%m-%d %H:%M"),
                }
            )
    except Exception:
        pass
    return out


def extract_full_article(url: str, max_chars: int = 1800) -> str:
    if not HAS_LXML or not url or any(skip in url for skip in ("news.google.com", "reddit.com")):
        return ""
    try:
        raw = http_get(url, timeout=10)
        doc = lxml.html.fromstring(raw.decode("utf-8", "replace"))
        for bad in doc.xpath("//script|//style|//nav|//header|//footer|//aside|//form|//noscript|//svg"):
            bad.drop_tree()
        paras = []
        for p in doc.xpath("//article//p | //main//p | //p"):
            txt = re.sub(r"\s+", " ", (p.text_content() or "")).strip()
            if len(txt) >= 55 and not any(
                s in txt.lower() for s in ("cookie", "subscribe to our", "all rights reserved", "copyright ©")
            ):
                if txt not in paras:
                    paras.append(txt)
            if sum(len(x) for x in paras) >= max_chars:
                break
        return " ".join(paras)[:max_chars]
    except Exception:
        return ""


def enrich_top_clusters(clusters_by_domain: Dict[str, List[Dict]], per_domain: int = 4) -> int:
    targets = []
    for clist in clusters_by_domain.values():
        direct = [
            c
            for c in clist
            if c.get("url") and not any(s in c["url"] for s in ("news.google.com", "reddit.com"))
        ]
        targets.extend(direct[:per_domain])

    enriched = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {ex.submit(extract_full_article, c["url"]): c for c in targets}
        for fut in concurrent.futures.as_completed(fut_map):
            c = fut_map[fut]
            body = fut.result()
            if body and len(body) > len(c.get("snippet", "")):
                c["full_text"] = body
                enriched += 1
    return enriched


def compute_target_base(now_myt: datetime.datetime, mode: str, next_num: str) -> str:
    if mode == "daily":
        return now_myt.strftime("%Y-%m-%d")
    iso_year, iso_week, _ = now_myt.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def render_brief_digest(payload: Dict, per_desk: int = 8) -> str:
    """Renders a compact, pre-ranked Markdown briefing (~22-32 KB) to cut LLM input tokens by ~60%."""
    lines: List[str] = []
    cont = payload.get("continuity") or {}
    stats = payload.get("stats") or {}
    lines.append(f"# Daily Pre-Ranked News Digest ({payload.get('edition_date')})")
    lines.append("")
    lines.append(f"- **Generated (MYT):** {payload.get('generated_at_myt')}")
    lines.append(f"- **Last Published Edition Timestamp:** {cont.get('last_published_at') or 'Unknown'}")
    lines.append(f"- **Rolling Window:** {payload.get('window_hours')} hours (includes 12h safety overlap)")
    lines.append(
        f"- **Collector Health:** {stats.get('feeds_succeeded')}/{stats.get('feeds_total')} feeds OK, "
        f"{stats.get('raw_articles_fetched')} raw -> {stats.get('clustered_events')} clusters "
        f"({stats.get('skipped_already_published')} exact published URLs skipped)"
    )
    lines.append("")

    # Markets
    mkts = payload.get("markets") or []
    if mkts:
        lines.append("## Live Markets")
        lines.append("| Instrument | Price | 1D | 5D |")
        lines.append("| :--- | ---: | ---: | ---: |")
        for m in mkts:
            lines.append(f"| {m['name']} | {m['price']} | {m.get('change_1d', m.get('change', ''))} | {m.get('change_weekly', '')} |")
        lines.append("")

    def _fmt_cluster(idx: int, c: Dict) -> List[str]:
        tags = []
        if c.get("is_post_publish"):
            tags.append("NEW-AFTER-LAST-EDITION")
        else:
            tags.append("OVERLAP-SAFETY-NET")
        if c.get("crisis_terms"):
            tags.append("CRISIS:" + ",".join(c["crisis_terms"][:2]))
        if c.get("multi_source_count", 1) >= 2:
            tags.append(f"{c['multi_source_count']}x sources")
        tag_str = " · ".join(tags)
        u = c.get("url") or ""
        url_note = "[GNews redirect — resolve direct publisher URL via search_web]" if "news.google.com" in u else u
        block = [
            f"{idx}. **{c.get('title', '').strip()}** ({c.get('source', '')} | {c.get('published_myt', '')} MYT | {tag_str})",
            f"   - URL: {url_note}",
        ]
        if c.get("all_sources") and len(c["all_sources"]) > 1:
            block.append(f"   - Also reported by: {', '.join(c['all_sources'][1:5])}")
        body = (c.get("full_text") or c.get("snippet") or "").strip()
        if body:
            block.append(f"   - Context: {body[:240]}")
        return block

    # Post-publish & crisis spotlight
    spotlight = payload.get("post_publish_spotlight") or []
    if spotlight:
        lines.append("## 🚨 Post-Publish Breaking & Crisis Spotlight (Check ALL of these first!)")
        for i, c in enumerate(spotlight, 1):
            lines.extend(_fmt_cluster(i, c))
        lines.append("")

    # Active threads
    threads = cont.get("active_developing_threads") or []
    if threads:
        lines.append("## 🔄 Active Multi-Day Threads (`system/active_threads.json`)")
        for t in threads:
            lines.append(
                f"- **{t.get('topic')}** (id: {t.get('id')}, last covered: {t.get('last_covered_date')}) — "
                f"Last status: {t.get('last_status', '')[:220]}"
            )
        lines.append("")

    desk_titles = [
        ("desk0_developing_threads", "🔄 Desk 0: Active Thread Feed Hits"),
        ("desk1_my_national", "🇲🇾 Desk 1: Malaysia National, Politics, Courts & MACC"),
        ("desk2_my_states", "🗺️ Desk 2: Malaysian States, Floods & Transport"),
        ("desk3_my_business", "💼 Desk 3: Malaysia Business, Banking, Bursa, SMEs & Wallet"),
        ("desk4_world", "🌍 Desk 4: World News, Geopolitics & ASEAN"),
        ("desk5_tech_ai_sci", "🤖 Desk 5: Global Tech, AI, Chips, Science & Cybersecurity"),
        ("desk6_health_edu_sports", "🏥 Desk 6: Health, Education, Sports & Culture"),
        ("desk7_deals_promos", "🎁 Desk 7: Worthwhile Malaysia Deals, Rebates & Perks"),
    ]
    domains = payload.get("domains") or {}
    for dkey, dtitle in desk_titles:
        clist = domains.get(dkey) or []
        if not clist:
            continue
        lines.append(f"## {dtitle}")
        cap = 12 if dkey == "desk0_developing_threads" else per_desk
        for i, c in enumerate(clist[:cap], 1):
            lines.extend(_fmt_cluster(i, c))
        lines.append("")

    # Academic
    acad = payload.get("academic_candidates") or {}
    hf = acad.get("huggingface_ai") or []
    ax = acad.get("arxiv_econ_qfin") or []
    if hf or ax:
        lines.append("## 📚 Academic Signals")
        for p in hf[:4]:
            lines.append(f"- [HF Paper] {p.get('title')} — {p.get('url', '')}")
        for p in ax[:4]:
            lines.append(f"- [arXiv] {p.get('title')} — {p.get('url', '')}")
        lines.append("")

    # Recent published headlines (do not repeat unchanged!)
    rec = cont.get("recent_published_headlines") or []
    if rec:
        lines.append("## 🗂 Recently Published Headlines (Avoid Unchanged Repeats — Only Follow Up If Something Changed)")
        for h in rec[:35]:
            lines.append(f"- {h}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    t0 = time.time()
    cfg = load_config()
    now_myt = datetime.datetime.now(MYT)

    mode = (sys.argv[1] if len(sys.argv) > 1 else cfg.get("default_mode", "daily")).lower()
    if mode not in ("weekly", "daily"):
        print(f"Unknown mode '{mode}'. Choose 'weekly' or 'daily'.", file=sys.stderr)
        sys.exit(1)

    mcfg = cfg.get("modes", {}).get(mode, {})
    per_dom_cap = int(mcfg.get("per_domain_cluster_cap", 22))
    fulltext_cap = int(mcfg.get("fulltext_per_domain", 6))

    # Dynamic rolling window anchored to last published timestamp (+12h overlap buffer)
    # so breaking news published 1 hour after yesterday's edition is NEVER missed!
    published_mem = extract_published_memory(days=3)
    last_published_epoch = parse_iso_epoch(published_mem.get("last_published_at"))
    if os.environ.get("WINDOW_HOURS"):
        window_hours = int(os.environ["WINDOW_HOURS"])
    elif mode == "daily":
        window_hours = compute_rolling_window_hours(
            published_mem.get("last_published_at"),
            min_hours=int(mcfg.get("min_window_hours", 42)),
            max_hours=int(mcfg.get("max_window_hours", 72)),
            overlap_hours=int(mcfg.get("overlap_buffer_hours", 12)),
        )
    else:
        window_hours = int(mcfg.get("window_hours", 168))
    cutoff_epoch = time.time() - window_hours * 3600

    feeds = build_feeds(mode=mode)

    # Inject targeted follow-up feeds for every active developing story thread!
    active_threads = load_active_threads(only_active=True)
    for th in active_threads:
        kw = (th.get("search_query") or th.get("topic") or "").strip()
        if not kw:
            continue
        t_label = f"Thread Follow-Up: {th.get('topic', kw)[:45]}"
        feeds.append(("desk0_developing_threads", t_label, gnews(f"{kw} when:3d"), 6))
        kw_zh = (th.get("search_query_zh") or "").strip()
        if kw_zh:
            feeds.append(("desk0_developing_threads", f"{t_label} (ZH)", gnews_zh(f"{kw_zh} when:3d"), 6))

    tickers = cfg.get("market_tickers", [])

    all_raw: List[Dict] = []
    failures: List[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(fetch_single_feed, f, cutoff_epoch) for f in feeds]
        fut_mkt = ex.submit(fetch_market_snapshot, tickers, mode)
        fut_hn = ex.submit(fetch_hackernews_top, 180 if mode == "weekly" else 110, window_hours)
        fut_hf = ex.submit(fetch_hf_daily_papers, 5)
        fut_arxiv_econ = ex.submit(search_arxiv, "cat:econ.GN OR cat:q-fin.GN", 5)

        for f in concurrent.futures.as_completed(futs):
            parsed, err = f.result()
            if err:
                failures.append(err)
            else:
                all_raw.extend(parsed)

        markets = fut_mkt.result()
        all_raw.extend(fut_hn.result())
        hf_papers = fut_hf.result()
        arxiv_econ = fut_arxiv_econ.result()

    # Deduplicate ONLY against URLs actually published in the last 3 days' docs/*.md!
    # Never drop stories just because a prior fetch saw them without publishing them.
    if mode == "daily" and os.environ.get("NO_PUBLISHED_FILTER") != "1":
        fresh_articles, skipped_published = filter_against_published(
            all_raw, published_urls=published_mem.get("published_urls", set())
        )
    else:
        fresh_articles, skipped_published = all_raw, 0

    by_domain_raw: Dict[str, List[Dict]] = {}
    for a in fresh_articles:
        by_domain_raw.setdefault(a["domain"], []).append(a)

    clustered_by_domain: Dict[str, List[Dict]] = {}
    for dom, raw_list in by_domain_raw.items():
        clustered_by_domain[dom] = cluster_articles(
            raw_list, last_published_epoch=last_published_epoch
        )[:per_dom_cap]

    fulltext_count = enrich_top_clusters(clustered_by_domain, per_domain=fulltext_cap)
    post_publish_spotlight = build_post_publish_spotlight(clustered_by_domain, limit=18)
    git_history, next_num = load_git_published_history(limit=8)
    base_id = compute_target_base(now_myt, mode, next_num)

    payload = {
        "generated_at_myt": now_myt.strftime("%Y-%m-%d %H:%M:%S MYT"),
        "issue_id": base_id,
        "next_article_num": next_num,
        "edition_date": now_myt.strftime("%Y-%m-%d"),
        "mode": mode,
        "target_en_path": f"docs/{base_id}-en.md",
        "target_zh_path": f"docs/{base_id}-zh.md",
        "window_hours": window_hours,
        "continuity": {
            "last_published_at": published_mem.get("last_published_at"),
            "recent_editions_checked": published_mem.get("edition_ids", []),
            "published_urls_deduped_against": len(published_mem.get("published_urls", set())),
            "active_developing_threads": active_threads,
            "recent_published_headlines": published_mem.get("recent_headlines", [])[:40],
        },
        "stats": {
            "feeds_total": len(feeds),
            "feeds_succeeded": len(feeds) - len(failures),
            "feeds_failed": len(failures),
            "raw_articles_fetched": len(all_raw),
            "fresh_candidates": len(fresh_articles),
            "skipped_already_published": skipped_published,
            "clustered_events": sum(len(v) for v in clustered_by_domain.values()),
            "post_publish_spotlight_count": len(post_publish_spotlight),
            "full_articles_extracted": fulltext_count,
            "elapsed_sec": round(time.time() - t0, 2),
        },
        "markets": markets,
        "post_publish_spotlight": post_publish_spotlight,
        "past_published_issues_in_git": git_history,
        "domains": clustered_by_domain,
        "academic_candidates": {
            "huggingface_ai": hf_papers,
            "arxiv_econ_qfin": arxiv_econ,
        },
        "feed_failures": failures,
    }

    out_json = CACHE_DIR / "latest_collected.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    digest_md = render_brief_digest(payload, per_desk=8)
    out_digest = CACHE_DIR / "brief_digest.md"
    out_digest.write_text(digest_md, encoding="utf-8")

    print(
        json.dumps(
            {
                "issue_id": base_id,
                "mode": mode,
                "brief_digest_bytes": len(digest_md.encode("utf-8")),
                **payload["stats"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
