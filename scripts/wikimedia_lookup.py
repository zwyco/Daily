#!/usr/bin/env python3
"""Zero-Key Person, Institution & Landmark Photo + Background Lookup (Wikipedia & Wikimedia Commons).

Solves two major reader pain points safely and legally:
  1. Visual Recognition: Retrieves 100% legal Wikimedia Commons / Wikipedia portrait & landmark
     image URLs (never scraping copyrighted newspaper press photos).
  2. "Who & What Is This?": Retrieves concise factual background bios and direct Wikipedia
     links in both English and Chinese so readers immediately understand unfamiliar figures,
     regulators, laws, or institutions.

CLI Usage:
  python3 scripts/wikimedia_lookup.py "Anwar Ibrahim" "Bank Negara Malaysia" "Abang Johari Openg"
"""
import json
import sys
import urllib.parse
import urllib.request
from typing import Dict, List

UA = "MalaysianNewsBot/3.1 (https://github.com/zwyco/MalaysianNews; Educational Open Knowledge Lookup)"


def fetch_wiki_summary(title: str, lang: str = "en") -> Dict:
    slug = urllib.parse.quote(title.replace(" ", "_"))
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{slug}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        thumb = (data.get("thumbnail") or {}).get("source", "")
        orig = (data.get("originalimage") or {}).get("source", "")
        page_url = ((data.get("content_urls") or {}).get("desktop") or {}).get("page", "")
        return {
            "query": title,
            "lang": lang,
            "resolved_title": data.get("title", title),
            "description": data.get("description", ""),
            "extract": (data.get("extract") or "")[:500],
            "thumbnail_url": thumb,
            "original_image_url": orig,
            "wikipedia_url": page_url,
            "license_note": "Wikimedia Commons / Wikipedia (verify per-file CC/PD attribution on file page)",
        }
    except Exception as exc:
        return {"query": title, "lang": lang, "error": f"{type(exc).__name__}: {exc}"}


def lookup_entities(entities: List[str]) -> Dict[str, Dict]:
    out: Dict[str, Dict] = {}
    for ent in entities:
        out[ent] = {
            "en": fetch_wiki_summary(ent, "en"),
            "zh": fetch_wiki_summary(ent, "zh"),
        }
    return out


if __name__ == "__main__":
    targets = sys.argv[1:] or ["Anwar Ibrahim", "Bank Negara Malaysia", "Abang Johari Openg"]
    print(json.dumps(lookup_entities(targets), ensure_ascii=False, indent=2))
