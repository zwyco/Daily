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
    if len(links) < 55:
        warnings.append(f"{path.name}: expected full newspaper link density (>=55 links), found {len(links)}")

    # Verify deep-article URLs (paths beyond bare domain homepage '/')
    deep_links = [
        u for _, u in links
        if re.search(r"https?://[^/]+/(?:[^?\s]{4,}|\?p=\d+)", u)
    ]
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
                "date": date_str,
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


def render_clean_directory(records: List[Dict[str, Any]]) -> str:
    if not records:
        return "_No daily editions published yet._"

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
                lines.append(
                    f"- `{r['short_badge']}` · [EN: {r['title_en']}]({r['paths']['en']}) ｜ [中文：{r['title_zh']}]({r['paths']['zh']})"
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

    template = f"""# ☀️ Daily · 每日世界与大马早报

Daily bilingual newspaper (**English** & **Chinese**) keeping you effortlessly in sync with everything happening across **Malaysia and the world** — politics, economy, states, global shifts, tech/AI, sports, hidden ground rules, and worthwhile deals.

每日更新（独立 **英文版** 与 **中文版**）：每天一页，轻松跟上**马来西亚与全世界**正在发生的大事、人物背景、真实落地逻辑与实用省钱资讯。

---

## 🚀 Three Ways to Read & Listen · 三种阅读与听报方式

| Way to Use | How to Access | Best For |
| :--- | :--- | :--- |
| **1. 📲 Install the App (PWA)**<br>安装手机 / 电脑桌面应用 | Open **[news.zwyco.com](https://news.zwyco.com)** → tap **`⚙️`** in the top-right:<br>• **iPhone / iPad (Safari):** Tap **Share (↑)** → **Add to Home Screen (添加到主屏幕)**<br>• **Android / Desktop:** Tap **Install App** inside `⚙️` (or address bar install icon) | Full-screen distraction-free reading, **automatic device Dark/Light theme**, **`🎧` voice listening (`Yu-shu` / custom voices)**, offline cache & live **`🟢` sync check** |
| **2. 🌐 Read on the Website**<br>网页端直接在线阅读与听报 | Visit **[https://news.zwyco.com](https://news.zwyco.com)** *(mirror: [zwyco.github.io/Daily](https://zwyco.github.io/Daily/))* | Instant reading & `🎧` audio listening in any browser with section jump-chips, keyword search (`🔍`), and font-size controls |
| **3. 📖 Read Directly on GitHub**<br>在 GitHub 直接阅读原文 | Click any **`EN`** or **`中文`** edition link in the **Daily Archive** right below (all raw `.md` editions live in [`docs/`](docs/)) | Fast raw Markdown reading, starring/forking, or submitting a [10-second error report / deal tip](https://github.com/zwyco/Daily/issues/new?template=feedback.yml) |

> 🛠️ **Want to see how this automated newspaper + PWA is built (or build your own)?**  
> Everything is open-sourced in **[`system/`](system/)**: read the **[Complete Beginner Blueprint (`system/GUIDE.md`)](system/GUIDE.md)**, the **[Low-Token AI Prompt (`system/PROMPT.md`)](system/PROMPT.md)**, and the **[Article Templates (`system/templates/`)](system/templates/)**.

---

{start_tag}

{directory_md}

{end_tag}

---

<sub>📂 Articles & PWA: [docs/](docs/) · ⚙️ Engine, Prompt & Setup Guide: [system/GUIDE.md](system/GUIDE.md) · 🚩 [Report Error / Submit Tip](https://github.com/zwyco/Daily/issues/new?template=feedback.yml) · ⚖️ [LICENSE](LICENSE) & [DISCLAIMER](system/DISCLAIMER.md)</sub>
"""
    README_PATH.write_text(template, encoding="utf-8")


def main() -> None:
    records, warnings = discover_articles()
    directory_md = render_clean_directory(records)
    update_readme(directory_md)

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
