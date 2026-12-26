#!/usr/bin/env python3
"""Article Validator, PWA Manifest Builder (`docs/index.json`), and
Auto-Updater for the `ruanyf/weekly`-Style `README.md` Directory.

Where articles live:
  - Daily issues:  `docs/001-2026-12-26-en.md` and `docs/001-2026-12-26-zh.md`
  - Weekly issues: `docs/W52-2026-en.md`       and `docs/W52-2026-zh.md` (optional)

Every time you run `python3 scripts/build_index.py`:
  1. Validates quality, visual assets, 'Who & Background' cards, 'What Most People Don't Know'
     curiosity boxes, ground-reality analysis, clickable links, and legal disclaimers.
  2. Builds `docs/index.json` so your future PWA app can auto-detect new articles and push notifications.
  3. Automatically rewrites the Year -> Month clickable article list in `README.md`!
"""
import datetime
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
README_PATH = ROOT / "README.md"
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


def validate_article(md_text: str, lang: str, path: pathlib.Path) -> List[str]:
    warnings: List[str] = []
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", md_text)
    if len(links) < 12:
        warnings.append(f"{path.name}: expected comprehensive links (>=12), found {len(links)}")

    has_img = bool(re.search(r"!\[[^\]]*\]\([^)]+\)|<img\s+[^>]*src=", md_text))
    if not has_img:
        warnings.append(f"{path.name}: missing inline photos or SVG visual charts")

    if "👤" not in md_text:
        warnings.append(f"{path.name}: missing '👤 Who & Background' person/institution profile cards")

    low = md_text.lower()
    if lang == "en":
        if "don't know" not in low and "did you know" not in low:
            warnings.append(f"{path.name}: missing 'What Most People Don't Know' curiosity interlude")
        if "ground" not in low and "real practice" not in low:
            warnings.append(f"{path.name}: missing 'Real Malaysia Ground Practice' analysis")
        if "disclaimer" not in low:
            warnings.append(f"{path.name}: missing legal disclaimer footer")
    elif lang == "zh":
        if "不知道" not in md_text and "冷知识" not in md_text:
            warnings.append(f"{path.name}: missing '多数人不知道 / 冷知识' curiosity interlude")
        if "真实" not in md_text and "落地" not in md_text and "潜规则" not in md_text:
            warnings.append(f"{path.name}: missing '大马真实落地 / 潜规则' analysis")
        if "免责声明" not in md_text:
            warnings.append(f"{path.name}: missing Chinese legal disclaimer footer")
    return warnings


def format_date_badge(date_str: str) -> Tuple[int, int, str]:
    """Returns (year, month, 'SAT · 26 Dec 2026 · W52') from 'YYYY-MM-DD'."""
    dt = datetime.date.fromisoformat(date_str)
    wd = WEEKDAY_SHORT[dt.weekday()]
    iso_yr, iso_wk, _ = dt.isocalendar()
    pretty = f"{wd} · {dt.day:02d} {dt.strftime('%b')} {dt.year} · W{iso_wk:02d}"
    return dt.year, dt.month, pretty


def discover_articles() -> Tuple[List[Dict[str, Any]], List[str]]:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    warnings: List[str] = []

    # Match `NNN-YYYY-MM-DD-en.md` (daily) or `WXX-YYYY-en.md` (optional weekly)
    en_files = sorted(DOCS_DIR.glob("*-en.md"), reverse=True)
    bases = [f.name[:-6] for f in en_files]

    # Also catch any orphan `-zh.md` missing `-en.md`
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

        if not en_path.exists():
            warnings.append(f"{base}: missing {en_path.name}")
        else:
            warnings.extend(validate_article(en_text, "en", en_path))

        if not zh_path.exists():
            warnings.append(f"{base}: missing {zh_path.name}")
        else:
            warnings.extend(validate_article(zh_text, "zh", zh_path))

        fm_en = parse_frontmatter(en_text)
        fm_zh = parse_frontmatter(zh_text)

        m_daily = re.match(r"^(\d{3,})-(\d{4}-\d{2}-\d{2})$", base)
        if m_daily:
            num_str = m_daily.group(1)
            date_str = m_daily.group(2)
            mode = str(fm_en.get("mode") or "daily")
        else:
            num_str = str(fm_en.get("article_num") or base)
            date_str = str(fm_en.get("date") or fm_zh.get("date") or "2026-12-26")
            mode = str(fm_en.get("mode") or "weekly")

        year, month, badge = format_date_badge(date_str)
        story_count = fm_en.get("story_count") or fm_zh.get("story_count") or 20

        records.append(
            {
                "id": base,
                "article_num": num_str,
                "mode": mode,
                "date": date_str,
                "year": year,
                "month": month,
                "date_badge": badge,
                "story_count": story_count,
                "read_time_min": fm_en.get("read_time_min") or 15,
                "title_en": fm_en.get("title") or base,
                "title_zh": fm_zh.get("title") or base,
                "summary_en": fm_en.get("summary") or "",
                "summary_zh": fm_zh.get("summary") or "",
                "cover_image": fm_en.get("cover_image") or fm_zh.get("cover_image") or "",
                "tags": fm_en.get("tags") or [],
                "paths": {
                    "en": f"docs/{base}-en.md",
                    "zh": f"docs/{base}-zh.md",
                },
            }
        )

    records.sort(key=lambda r: (r["date"], str(r["article_num"])), reverse=True)
    return records, warnings


def render_ruanyf_directory(records: List[Dict[str, Any]]) -> str:
    if not records:
        return "_No articles published yet._"

    by_ym: Dict[int, Dict[int, List[Dict[str, Any]]]] = {}
    for r in records:
        by_ym.setdefault(r["year"], {}).setdefault(r["month"], []).append(r)

    lines: List[str] = []
    for yr in sorted(by_ym.keys(), reverse=True):
        lines.append(f"## {yr}")
        lines.append("")
        for mo in sorted(by_ym[yr].keys(), reverse=True):
            en_m, zh_m = MONTH_NAMES.get(mo, (f"Month {mo}", f"{mo}月"))
            lines.append(f"**{en_m} · {zh_m}**")
            lines.append("")
            for r in by_ym[yr][mo]:
                num_lbl = f"Article #{r['article_num']}" if str(r["article_num"]).isdigit() else str(r["article_num"])
                zh_num = f"第 {r['article_num']} 期" if str(r["article_num"]).isdigit() else str(r["article_num"])
                lines.append(
                    f"- **{num_lbl} / {zh_num}** (`{r['date_badge']}` · {r['story_count']} stories)"
                    f"\n  - 🇬🇧 **EN:** [{r['title_en']}]({r['paths']['en']})"
                    f"\n  - 🇨🇳 **中文:** [{r['title_zh']}]({r['paths']['zh']})"
                )
            lines.append("")
    return "\n".join(lines).strip()


def update_readme(directory_md: str) -> None:
    start_tag = "<!-- ARTICLES_START -->"
    end_tag = "<!-- ARTICLES_END -->"
    if README_PATH.exists():
        cur = README_PATH.read_text(encoding="utf-8")
        if start_tag in cur and end_tag in cur:
            before = cur.split(start_tag, 1)[0]
            after = cur.split(end_tag, 1)[1]
            README_PATH.write_text(
                f"{before}{start_tag}\n\n{directory_md}\n\n{end_tag}{after}",
                encoding="utf-8",
            )
            return

    # Bootstrap clean ruanyf/weekly-inspired README if markers aren't present yet
    template = f"""# 🇲🇾 MalaysianNews · 大马全域深度日报

Daily all-field Malaysia intelligence reports in **English** and **Chinese** — covering everything that happened across economy, SMEs, Parliament, courts, states, healthcare, tech, and global spillover, enriched with **real Malaysian ground practice**, **👤 Who & Background visual cards**, and **💡 What Most People Don't Know** interludes.

这里记录马来西亚每日全域深度新闻与底层逻辑（提供独立 **英文版** 与 **中文版**）：不仅汇总当天全马政经、商业、民生、司法、东西马州属与科技大事，更拆解**官方通稿背后的真实落地潜规则**、**人物与机构背景图鉴**，以及**多数人不知道的冷知识**。

> 🔔 **Feed / Future PWA Auto-Update Manifest:** [`docs/index.json`](docs/index.json) · ⚖️ **Legal & Fair-Dealing Notice:** [`DISCLAIMER.md`](DISCLAIMER.md)

---

{start_tag}

{directory_md}

{end_tag}

---

### ⚙️ Open-Source Pipeline & Documentation (开源脚本与学习指南)
The news articles above are the heart of this repository (`docs/`). If you want to explore or fork the Python news/paper/Wikimedia aggregation engine behind it:
- **Setup & CLI Usage:** [`SETUP.md`](SETUP.md)
- **Step-by-Step Self-Learning Architecture Guide:** [`ARCHITECTURE.md`](ARCHITECTURE.md)
- **Dual License & Disclaimers:** Code under [MIT](LICENSE) · Articles under [CC BY-NC 4.0](LICENSE) · Read [`DISCLAIMER.md`](DISCLAIMER.md) (*Informational & educational fair-dealing synthesis only; not financial, tax, legal, or medical advice.*)
"""
    README_PATH.write_text(template, encoding="utf-8")


def main() -> None:
    records, warnings = discover_articles()
    directory_md = render_ruanyf_directory(records)
    update_readme(directory_md)

    now_str = datetime.datetime.now(MYT).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    daily_recs = [r for r in records if r["mode"] == "daily"]
    weekly_recs = [r for r in records if r["mode"] == "weekly"]

    manifest = {
        "project": "MalaysianNews",
        "repo": "https://github.com/zwyco/MalaysianNews",
        "schema_version": "3.1-ruanyf-pwa",
        "updated_at": now_str,
        "latest": records[0] if records else None,
        "latest_daily": daily_recs[0] if daily_recs else None,
        "latest_weekly": weekly_recs[0] if weekly_recs else None,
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
