#!/usr/bin/env python3
"""Article Validator, PWA Manifest Builder (`docs/index.json`), and
Auto-Updater for the Clean Single-Line Daily `README.md` Archive.

Filename Standard (Option 1 — Pure ISO Date):
  - Daily issues:  `docs/2026-12-26-en.md` and `docs/2026-12-26-zh.md`

README Archive Format (1 clean scannable line per day with short punchy hook titles):
  - `12-26 SAT` · [EN: When KLCI Quietly Became 50](docs/2026-12-26-en.md) ｜ [中文：当马股“30大”变成50股](docs/2026-12-26-zh.md)
"""
import datetime
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
README_EN_PATH = ROOT / "README.md"
README_ZH_PATH = ROOT / "README.zh.md"
MYT = datetime.timezone(datetime.timedelta(hours=8))

MONTH_NAMES = {
    1: ("January", "一月"),
    2: ("February", "二月"),
    3: ("March", "三月"),
    4: ("April", "四月"),
    5: ("May", "五月"),
    6: ("June", "六月"),
    7: ("July", "七月"),
    8: ("August", "八月"),
    9: ("September", "九月"),
    10: ("October", "十月"),
    11: ("November", "十一月"),
    12: ("December", "十二月"),
}

WEEKDAY_SHORT = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


def parse_frontmatter(md_text: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {}
    if not md_text.startswith("---\n"):
        return meta
    end = md_text.find("\n---\n", 4)
    if end == -1:
        return meta
    for line in md_text[4:end].splitlines():
        if ":" not in line or line.strip().startswith("#"):
            continue
        k, val = line.split(":", 1)
        k, val = k.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            meta[k] = [x.strip().strip('"').strip("'") for x in val[1:-1].split(",") if x.strip()]
        elif val.isdigit():
            meta[k] = int(val)
        else:
            meta[k] = val.strip('"').strip("'")
    return meta


def _is_deep_url(url: str) -> bool:
    return bool(re.search(r"https?://[^/]+/(?:[^?\s]{4,}|\?p=\d+)", url))


def _count_stories(md_text: str) -> int:
    """Counts substantive stories across Part 0/1/2/3 for honest frontmatter story_count validation."""
    body = md_text.split("\n---\n", 1)[-1] if md_text.startswith("---\n") else md_text
    # Features (### 1. ...), numbered stories (1. **[...), and compact briefs (- **[...)
    features = re.findall(r"^###\s+(?:Feature\s+\d+|焦点\s*\d+|\d+\.)", body, re.MULTILINE)
    numbered = re.findall(r"^\d+\.\s+\*\*\[", body, re.MULTILINE)
    compact = re.findall(r"^-\s+\*\*\[", body, re.MULTILINE)
    return len(features) + len(numbered) + len(compact)


def validate_article(md_text: str, lang: str, path: pathlib.Path, fm: Dict[str, Any]) -> List[str]:
    warnings: List[str] = []
    title = str(fm.get("title") or "")
    max_len = 52 if lang == "en" else 26
    if not title or len(title) > max_len:
        warnings.append(f"{path.name}: frontmatter 'title' must be short & punchy (<={max_len} chars), got {len(title)}: '{title}'")

    # Ensure no Wikipedia factual links (Wikimedia Commons photo license credits are fine)
    wiki_links = re.findall(r"https?://[a-z]{2,3}\.wikipedia\.org/wiki/[^\s)]+", md_text)
    if wiki_links:
        warnings.append(f"{path.name}: found {len(wiki_links)} Wikipedia link(s); use official primary portals from official_resources.py instead")

    # Ensure zero raw .svg charts
    if re.search(r"\.svg\)", md_text):
        warnings.append(f"{path.name}: uses raw .svg image which can clip text on GitHub")

    # Prevent confusing inline `backtick` grey boxes inside prose (looks like unclickable buttons to readers!)
    body_after_fm = md_text.split("\n---\n", 1)[-1] if md_text.startswith("---\n") else md_text
    backticks = re.findall(r"`[^`\n]+`", body_after_fm)
    if backticks:
        warnings.append(
            f"{path.name}: found {len(backticks)} inline code backtick(s) like {backticks[:3]}—use plain bold or real clickable links so readers don't mistake grey pills for broken buttons"
        )

    links = re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", md_text)
    deep_links = [u for _, u in links if _is_deep_url(u)]
    unique_deep_links = set(u.rstrip("/").lower() for u in deep_links)

    date_str = str(fm.get("date") or path.name[:10])
    is_deep_v2 = (str(fm.get("edition_format") or "").lower() == "deep-v2") or (date_str >= "2026-12-30")

    if is_deep_v2:
        # Deep-V2 Quality Standard: Depth & Authenticity over Empty Link Stuffing!
        if not fm.get("published_at"):
            warnings.append(f"{path.name}: missing frontmatter 'published_at' ISO MYT timestamp (required for rolling coverage continuity)")
        if not fm.get("coverage_window"):
            warnings.append(f"{path.name}: missing frontmatter 'coverage_window' (shows exact hours covered since last edition)")

        if len(unique_deep_links) < 28:
            warnings.append(
                f"{path.name}: expected >=28 unique deep article/resource URLs, found {len(unique_deep_links)}"
            )

        # Require Part 0 Catch-Up / Developing Threads section
        if "🔄" not in md_text:
            warnings.append(f"{path.name}: missing Part 0 '🔄' Developing Stories & Yesterday's Catch-Up section")

        # Ban bare Fast-Wire multi-link dumps (3+ '·'-separated links on one bullet with zero explanation)
        for line_no, line in enumerate(body_after_fm.splitlines(), 1):
            if line.lstrip().startswith("-") and line.count("·") >= 2:
                line_links = re.findall(r"\[[^\]]+\]\(https?://[^)\s]+\)", line)
                if len(line_links) >= 3:
                    warnings.append(
                        f"{path.name}: line ~{line_no} looks like a bare multi-link Fast-Wire dump ({len(line_links)} links on one line)—every story must be genuinely explained"
                    )

        # Verify every numbered story has real explanation depth AND uses a deep article URL (no bare homepages!)
        shallow_items = []
        homepage_items = []
        min_item_chars = 160 if lang == "en" else 65
        for m in re.finditer(r"^(\d+)\.\s+\*\*\[([^\]]+)\]\((https?://[^)\s]+)\)\*\*(.*)$", body_after_fm, re.MULTILINE):
            num, h_txt, primary_url, rest = m.group(1), m.group(2), m.group(3), m.group(4)
            plain_rest = re.sub(r"\[([^\]]+)\]\(https?://[^)\s]+\)", r"\1", rest)
            plain_rest = re.sub(r"[*_`—–\-]+", " ", plain_rest).strip()
            if len(plain_rest) < min_item_chars:
                shallow_items.append(f"#{num} ({len(plain_rest)} chars)")
            if not _is_deep_url(primary_url):
                homepage_items.append(f"#{num} ({primary_url})")
        if shallow_items:
            warnings.append(
                f"{path.name}: {len(shallow_items)} numbered story/stories too shallow (<{min_item_chars} chars explanation): {', '.join(shallow_items[:6])}"
            )
        if homepage_items:
            warnings.append(
                f"{path.name}: {len(homepage_items)} numbered story/stories link to a bare domain homepage instead of a real article URL: {', '.join(homepage_items[:5])}"
            )
        gnews_links = [u for _, u in links if "news.google.com/rss/" in u.lower()]
        if gnews_links:
            warnings.append(
                f"{path.name}: contains {len(gnews_links)} raw Google News RSS redirect URL(s)—resolve to direct publisher URLs"
            )

        # Verify frontmatter story_count is honest (within ±6 of actual stories written)
        claimed = int(fm.get("story_count") or 0)
        actual = _count_stories(md_text)
        if actual < 22:
            warnings.append(f"{path.name}: expected >=22 substantive explained stories, found {actual}")
        if claimed and abs(claimed - actual) > 6:
            warnings.append(
                f"{path.name}: frontmatter story_count ({claimed}) does not match actual substantive stories ({actual})—keep story_count honest"
            )
    else:
        # Legacy v1 archive validation (preserves historical 2026-12-26..29 checks cleanly)
        if len(links) < 55:
            warnings.append(f"{path.name}: expected full newspaper link density (>=55 links), found {len(links)}")
        if len(deep_links) < 45:
            warnings.append(
                f"{path.name}: too many generic homepage links! Expected >=45 deep article/resource URLs, found {len(deep_links)}"
            )

    has_img = bool(re.search(r"!\[[^\]]*\]\([^)]+\)|<img\s+[^>]*src=", md_text))
    if not has_img:
        warnings.append(f"{path.name}: missing inline photos or PNG visual charts")

    if "👤" not in md_text:
        warnings.append(f"{path.name}: missing '👤' person/institution background dossier")

    low = md_text.lower()
    if lang == "en":
        for req_kw, label in (
            ("world", "International / World News desk"),
            ("don't know", "'What Most People Don't Know' curiosity box"),
            ("disclaimer", "Legal disclaimer footer"),
        ):
            if req_kw not in low:
                warnings.append(f"{path.name}: missing {label}")
    elif lang == "zh":
        if "国行" in md_text:
            warnings.append(f"{path.name}: contains ambiguous '国行' (commonly confused with Mainland China terms); use '国家银行' or '大马国家银行（BNM）'")
        for req_kw, label in (
            ("国际", "国际/世界新闻版块"),
            ("冷知识", "'多数人不知道的冷知识'栏目"),
            ("省钱", "'值得关注的省钱与好康'栏目"),
            ("免责声明", "法律免责声明"),
        ):
            if req_kw not in md_text:
                warnings.append(f"{path.name}: missing {label}")
    return warnings


def discover_articles() -> Tuple[List[Dict[str, Any]], List[str]]:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    warnings: List[str] = []

    en_files = sorted(DOCS_DIR.glob("*-en.md"), reverse=True)
    bases = [f.name[:-6] for f in en_files]
    for zf in DOCS_DIR.glob("*-zh.md"):
        b = zf.name[:-6]
        if b not in bases:
            bases.append(b)

    records: List[Dict[str, Any]] = []
    for base in bases:
        en_path = DOCS_DIR / f"{base}-en.md"
        zh_path = DOCS_DIR / f"{base}-zh.md"

        en_text = en_path.read_text(encoding="utf-8") if en_path.exists() else ""
        zh_text = zh_path.read_text(encoding="utf-8") if zh_path.exists() else ""
        fm_en = parse_frontmatter(en_text)
        fm_zh = parse_frontmatter(zh_text)

        if not en_path.exists():
            warnings.append(f"{base}: missing {en_path.name}")
        else:
            warnings.extend(validate_article(en_text, "en", en_path, fm_en))

        if not zh_path.exists():
            warnings.append(f"{base}: missing {zh_path.name}")
        else:
            warnings.extend(validate_article(zh_text, "zh", zh_path, fm_zh))

        date_str = str(fm_en.get("date") or fm_zh.get("date") or base[:10])
        dt = datetime.date.fromisoformat(date_str)
        wd = WEEKDAY_SHORT[dt.weekday()]
        short_day = f"{dt.month:02d}-{dt.day:02d} {wd}"

        records.append(
            {
                "id": base,
                "mode": str(fm_en.get("mode") or "daily"),
                "edition_format": str(fm_en.get("edition_format") or "v1"),
                "date": date_str,
                "published_at": str(fm_en.get("published_at") or fm_zh.get("published_at") or ""),
                "coverage_window": str(fm_en.get("coverage_window") or ""),
                "year": dt.year,
                "month": dt.month,
                "weekday": wd,
                "short_badge": short_day,
                "story_count": fm_en.get("story_count") or fm_zh.get("story_count") or 35,
                "read_time_min": fm_en.get("read_time_min") or 18,
                "title_en": fm_en.get("title") or base,
                "title_zh": fm_zh.get("title") or base,
                "summary_en": fm_en.get("summary") or "",
                "summary_zh": fm_zh.get("summary") or "",
                "cover_image": fm_en.get("cover_image") or fm_zh.get("cover_image") or "",
                "tags": fm_en.get("tags") or [],
                "paths": {
                    "en": f"docs/{base}-en.md",
                    "zh": f"docs/{base}-zh.md",
                    "audio_en": f"docs/audio/{base}-en.mp3",
                    "audio_zh": f"docs/audio/{base}-zh.mp3",
                },
                "audio_ready": {
                    "en": (DOCS_DIR / "audio" / f"{base}-en.mp3").exists(),
                    "zh": (DOCS_DIR / "audio" / f"{base}-zh.mp3").exists(),
                },
            }
        )

    records.sort(key=lambda r: r["date"], reverse=True)
    return records, warnings


def render_clean_directory(records: List[Dict[str, Any]], lang: str = "en") -> str:
    if not records:
        return "_尚无已发布的日报。_" if lang == "zh" else "_No daily editions published yet._"

    by_ym: Dict[int, Dict[int, List[Dict[str, Any]]]] = {}
    for r in records:
        by_ym.setdefault(r["year"], {}).setdefault(r["month"], []).append(r)

    lines: List[str] = []
    for yr in sorted(by_ym.keys(), reverse=True):
        lines.append(f"## {yr}")
        lines.append("")
        for mo in sorted(by_ym[yr].keys(), reverse=True):
            en_m, zh_m = MONTH_NAMES.get(mo, (f"Month {mo}", f"{mo}月"))
            lines.append(f"**{zh_m if lang == 'zh' else en_m}**")
            lines.append("")
            for r in by_ym[yr][mo]:
                if lang == "zh":
                    lines.append(
                        f"- `{r['short_badge']}` · [{r['title_zh']}]({r['paths']['zh']}) *(🇬🇧 [EN]({r['paths']['en']}))*"
                    )
                else:
                    lines.append(
                        f"- `{r['short_badge']}` · [{r['title_en']}]({r['paths']['en']}) *(🇨🇳 [中文版]({r['paths']['zh']}))*"
                    )
            lines.append("")
    return "\n".join(lines).strip()


def update_readme_file(path: pathlib.Path, directory_md: str) -> None:
    start_tag = "<!-- ARTICLES_START -->"
    end_tag = "<!-- ARTICLES_END -->"
    if path.exists():
        cur = path.read_text(encoding="utf-8")
        if start_tag in cur and end_tag in cur:
            before = cur.split(start_tag, 1)[0]
            after = cur.split(end_tag, 1)[1]
            path.write_text(
                f"{before}{start_tag}\n\n{directory_md}\n\n{end_tag}{after}",
                encoding="utf-8",
            )


def main() -> None:
    records, warnings = discover_articles()
    update_readme_file(README_EN_PATH, render_clean_directory(records, "en"))
    update_readme_file(README_ZH_PATH, render_clean_directory(records, "zh"))

    now_str = datetime.datetime.now(MYT).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    manifest = {
        "project": "Daily",
        "repo": "https://github.com/zwyco/Daily",
        "schema_version": "3.2-daily-newspaper",
        "updated_at": now_str,
        "latest": records[0] if records else None,
        "total_articles": len(records),
        "articles": records,
    }

    index_path = DOCS_DIR / "index.json"
    index_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out = {"index_path": str(index_path), "total_articles": len(records), "warnings": warnings}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if warnings and "--strict" in sys.argv:
        sys.exit(1)


if __name__ == "__main__":
    main()
