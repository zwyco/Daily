#!/usr/bin/env python3
"""Report Validator & PWA Auto-Update Manifest Builder (`reports/index.json`).

What this script does:
  1. Scans `reports/weekly/*` and `reports/daily/*` for separate `en.md` and `zh.md` reports.
  2. Parses YAML frontmatter (`title`, `subtitle`, `summary`, `date`, `tags`, `read_time_min`).
  3. Validates quality & safety checklists on every issue:
     - Both `en.md` and `zh.md` exist
     - Includes "What Most People Don't Know" / "多数人不知道" anti-boredom curiosity interludes
     - Includes "Ground Reality" / "真实落地" Malaysian practice sections
     - Includes clickable external source citations (`https://...`)
     - Includes the Legal & Fair-Dealing Disclaimer footer
  4. Syncs `meta.json` inside each issue folder and writes `reports/index.json` so your
     future PWA app can detect new issues and trigger auto-update notifications!
"""
import datetime
import json
import pathlib
import re
import sys
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"
MYT = datetime.timezone(datetime.timedelta(hours=8))


def parse_frontmatter(md_text: str) -> Dict[str, Any]:
    """Lightweight stdlib YAML-subset frontmatter parser (zero external dependencies)."""
    meta: Dict[str, Any] = {}
    if not md_text.startswith("---\n"):
        return meta
    end = md_text.find("\n---\n", 4)
    if end == -1:
        return meta
    block = md_text[4:end]
    for line in block.splitlines():
        if ":" not in line or line.strip().startswith("#"):
            continue
        k, val = line.split(":", 1)
        k = k.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            items = [x.strip().strip('"').strip("'") for x in val[1:-1].split(",") if x.strip()]
            meta[k] = items
        elif val.isdigit():
            meta[k] = int(val)
        else:
            meta[k] = val.strip('"').strip("'")
    return meta


def validate_markdown(md_text: str, lang: str, path: pathlib.Path) -> List[str]:
    warnings: List[str] = []
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", md_text)
    if len(links) < 5:
        warnings.append(f"{path.name}: fewer than 5 clickable external links found ({len(links)})")

    lower = md_text.lower()
    if lang == "en":
        if "don't know" not in lower and "did you know" not in lower:
            warnings.append(f"{path.name}: missing 'What Most People Don't Know' curiosity interlude")
        if "ground reality" not in lower and "real practice" not in lower:
            warnings.append(f"{path.name}: missing 'Ground Reality / Real Practice' analysis")
        if "disclaimer" not in lower:
            warnings.append(f"{path.name}: missing legal disclaimer footer")
    elif lang == "zh":
        if "不知道" not in md_text and "冷知识" not in md_text:
            warnings.append(f"{path.name}: missing '多数人不知道 / 冷知识' curiosity interlude")
        if "真实" not in md_text and "落地" not in md_text and "潜规则" not in md_text:
            warnings.append(f"{path.name}: missing '大马真实落地 / 潜规则' analysis")
        if "免责声明" not in md_text:
            warnings.append(f"{path.name}: missing Chinese legal disclaimer footer")
    return warnings


def extract_headings(md_text: str) -> List[str]:
    out = []
    for line in md_text.splitlines():
        if line.startswith("### "):
            out.append(line[4:].strip())
    return out[:15]


def build_all() -> Dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "weekly").mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "daily").mkdir(parents=True, exist_ok=True)

    all_warnings: List[str] = []
    catalog: Dict[str, List[Dict[str, Any]]] = {"weekly": [], "daily": []}

    for mode in ("weekly", "daily"):
        mode_dir = REPORTS_DIR / mode
        issue_dirs = sorted([d for d in mode_dir.iterdir() if d.is_dir()], reverse=True)
        for idir in issue_dirs:
            en_path = idir / "en.md"
            zh_path = idir / "zh.md"
            if not en_path.exists() and not zh_path.exists():
                continue

            en_text = en_path.read_text(encoding="utf-8") if en_path.exists() else ""
            zh_text = zh_path.read_text(encoding="utf-8") if zh_path.exists() else ""

            if not en_path.exists():
                all_warnings.append(f"{mode}/{idir.name}: missing en.md")
            else:
                all_warnings.extend(validate_markdown(en_text, "en", en_path))

            if not zh_path.exists():
                all_warnings.append(f"{mode}/{idir.name}: missing zh.md")
            else:
                all_warnings.extend(validate_markdown(zh_text, "zh", zh_path))

            fm_en = parse_frontmatter(en_text)
            fm_zh = parse_frontmatter(zh_text)

            meta_path = idir / "meta.json"
            existing_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

            issue_record = {
                "issue_id": fm_en.get("issue_id") or existing_meta.get("issue_id") or idir.name,
                "mode": mode,
                "date": fm_en.get("date") or fm_zh.get("date") or existing_meta.get("date") or "",
                "title_en": fm_en.get("title") or existing_meta.get("title_en") or idir.name,
                "subtitle_en": fm_en.get("subtitle") or existing_meta.get("subtitle_en") or "",
                "summary_en": fm_en.get("summary") or existing_meta.get("summary_en") or "",
                "title_zh": fm_zh.get("title") or existing_meta.get("title_zh") or idir.name,
                "subtitle_zh": fm_zh.get("subtitle") or existing_meta.get("subtitle_zh") or "",
                "summary_zh": fm_zh.get("summary") or existing_meta.get("summary_zh") or "",
                "read_time_min": fm_en.get("read_time_min") or existing_meta.get("read_time_min") or (12 if mode == "weekly" else 5),
                "tags": fm_en.get("tags") or existing_meta.get("tags") or [],
                "paths": {
                    "en": f"reports/{mode}/{idir.name}/en.md",
                    "zh": f"reports/{mode}/{idir.name}/zh.md",
                    "meta": f"reports/{mode}/{idir.name}/meta.json",
                },
                "covered_topics": existing_meta.get("covered_topics") or extract_headings(en_text),
            }

            # Persist enriched meta.json inside the issue directory
            merged_meta = {**existing_meta, **issue_record}
            meta_path.write_text(json.dumps(merged_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            catalog[mode].append(issue_record)

    now_str = datetime.datetime.now(MYT).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    manifest = {
        "project": "MalaysianNews",
        "repo": "https://github.com/zwyco/MalaysianNews",
        "schema_version": "3.0-pwa-ready",
        "updated_at": now_str,
        "latest_weekly": catalog["weekly"][0] if catalog["weekly"] else None,
        "latest_daily": catalog["daily"][0] if catalog["daily"] else None,
        "counts": {
            "weekly": len(catalog["weekly"]),
            "daily": len(catalog["daily"]),
        },
        "issues": catalog,
    }

    index_path = REPORTS_DIR / "index.json"
    index_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {"index_path": str(index_path), "counts": manifest["counts"], "warnings": all_warnings}


if __name__ == "__main__":
    result = build_all()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["warnings"] and "--strict" in sys.argv:
        sys.exit(1)
