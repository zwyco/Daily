#!/usr/bin/env python3
"""Real Academic Paper & Empirical Research Verifier (Zero API Keys Required).

Queries open scholarly databases so reports cite real, verifiable peer-reviewed
studies and working papers—never hallucinated references:
  1. OpenAlex REST API (250M+ peer-reviewed journal & working papers across all fields)
  2. arXiv Official API (CS, AI, Economics, Quantitative Finance preprints)
  3. Hugging Face Daily Papers API (Community top-voted AI papers)

CLI Usage:
  python3 scripts/paper_lookup.py "Malaysia subsidy inflation" "SME e-invoicing tax compliance"
"""
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List

UA = "MalaysianNewsResearchEngine/3.0 (https://github.com/zwyco/Daily; Open Academic Grounding)"


def _build_ssl_context() -> ssl.SSLContext:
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


def _http_get(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/json, application/xml, */*"},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return resp.read()


def _reconstruct_openalex_abstract(inv_idx: Dict) -> str:
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    pos_map = {}
    for word, positions in inv_idx.items():
        for p in positions:
            pos_map[p] = word
    if not pos_map:
        return ""
    words = [pos_map[i] for i in sorted(pos_map.keys())]
    return re.sub(r"\s+", " ", " ".join(words)).strip()


def search_openalex(query: str, per_page: int = 3, min_year: int = 2020) -> List[Dict]:
    q = urllib.parse.quote(query)
    url = (
        f"https://api.openalex.org/works?search={q}"
        f"&filter=publication_year:>{min_year - 1},has_abstract:true"
        f"&per-page={per_page}"
    )
    results = []
    try:
        data = json.loads(_http_get(url, timeout=15).decode("utf-8", "replace"))
        for w in data.get("results", []):
            title = (w.get("title") or "").strip()
            if not title:
                continue
            year = w.get("publication_year")
            cites = w.get("cited_by_count", 0)
            doi = w.get("doi") or w.get("id") or ""
            loc = w.get("primary_location") or {}
            src = (loc.get("source") or {}).get("display_name") or "Working Paper / Preprint"
            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in (w.get("authorships") or [])[:3]
            ]
            authors = [a for a in authors if a]
            abstract = _reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
            results.append(
                {
                    "engine": "OpenAlex",
                    "title": title,
                    "authors": ", ".join(authors) + (" et al." if len(w.get("authorships") or []) > 3 else ""),
                    "year": year,
                    "venue": src,
                    "citations": cites,
                    "url": doi,
                    "abstract": abstract[:600],
                }
            )
    except Exception as exc:
        results.append({"engine": "OpenAlex", "error": f"{type(exc).__name__}: {exc}", "query": query})
    return results


def search_arxiv(query: str, max_results: int = 3) -> List[Dict]:
    q = urllib.parse.quote(query if "cat:" in query else f"all:{query}")
    url = (
        f"http://export.arxiv.org/api/query?search_query={q}"
        f"&start=0&max_results={max_results}&sortBy=submittedDate&sortOrder=descending"
    )
    results = []
    try:
        raw = _http_get(url, timeout=15)
        root = ET.fromstring(raw)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("a:entry", ns):
            title = re.sub(r"\s+", " ", (entry.findtext("a:title", default="", namespaces=ns) or "")).strip()
            if not title:
                continue
            summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", default="", namespaces=ns) or "")).strip()
            pub = (entry.findtext("a:published", default="", namespaces=ns) or "")[:10]
            link = entry.findtext("a:id", default="", namespaces=ns) or ""
            authors = [
                (au.findtext("a:name", default="", namespaces=ns) or "").strip()
                for au in entry.findall("a:author", ns)[:3]
            ]
            cats = [c.attrib.get("term", "") for c in entry.findall("a:category", ns)[:2]]
            results.append(
                {
                    "engine": "arXiv",
                    "title": title,
                    "authors": ", ".join([a for a in authors if a]),
                    "year": pub,
                    "venue": f"arXiv ({', '.join(cats)})",
                    "citations": None,
                    "url": link,
                    "abstract": summary[:600],
                }
            )
    except Exception as exc:
        results.append({"engine": "arXiv", "error": f"{type(exc).__name__}: {exc}", "query": query})
    return results


def fetch_hf_daily_papers(limit: int = 5) -> List[Dict]:
    results = []
    try:
        data = json.loads(_http_get("https://huggingface.co/api/daily_papers", timeout=15).decode("utf-8", "replace"))
        items = sorted(data, key=lambda x: (x.get("paper") or {}).get("upvotes", 0), reverse=True)
        for item in items[:limit]:
            p = item.get("paper") or {}
            pid = p.get("id") or ""
            title = re.sub(r"\s+", " ", (p.get("title") or item.get("title") or "")).strip()
            summary = re.sub(r"\s+", " ", (p.get("summary") or item.get("summary") or "")).strip()
            upvotes = p.get("upvotes", 0)
            authors = [a.get("name", "") for a in (p.get("authors") or [])[:3] if a.get("name")]
            results.append(
                {
                    "engine": "HuggingFace Papers",
                    "title": title,
                    "authors": ", ".join(authors) + (" et al." if len(p.get("authors") or []) > 3 else ""),
                    "year": (p.get("publishedAt") or "")[:10],
                    "venue": f"arXiv:{pid} ({upvotes} upvotes)",
                    "citations": upvotes,
                    "url": f"https://arxiv.org/abs/{pid}" if pid else "https://huggingface.co/papers",
                    "abstract": summary[:600],
                }
            )
    except Exception as exc:
        results.append({"engine": "HuggingFace", "error": f"{type(exc).__name__}: {exc}"})
    return results


def lookup_topics(queries: List[str]) -> Dict[str, List[Dict]]:
    out = {}
    for q in queries:
        oa = [r for r in search_openalex(q, per_page=3) if "error" not in r]
        ax = [r for r in search_arxiv(q, max_results=2) if "error" not in r]
        out[q] = oa + ax
    return out


if __name__ == "__main__":
    qs = sys.argv[1:] or ["Malaysia economic policy SME", "AI agent reasoning verification"]
    bundle = {
        "hf_top_papers": fetch_hf_daily_papers(limit=4),
        "topic_papers": lookup_topics(qs),
    }
    print(json.dumps(bundle, ensure_ascii=False, indent=2))
