#!/usr/bin/env python3
"""Studio Neural News-Anchor Audio Generator (`docs/audio/YYYY-MM-DD-{en,zh}.mp3`).

Uses Microsoft Edge Neural TTS (`edge-tts`, 100% free, zero API keys) to turn each
daily Markdown newspaper into a natural, human-sounding broadcast podcast episode:
  - Chinese Voice: `zh-CN-YunxiNeural` (Warm, natural male news anchor — zero robotic cadence)
  - English Voice: `en-US-AndrewMultilingualNeural` (Clear, authoritative international anchor)

Smart Incremental Caching:
  Stores a tiny `.sha256` hash next to each `.mp3` so unchanged past editions are
  skipped instantly—only new or edited `.md` files get synthesized!

Usage:
  pip3 install edge-tts
  python3 scripts/generate_audio.py            # Generates/updates audio for latest 3 editions
  python3 scripts/generate_audio.py --all      # Generates audio for all editions
"""
import asyncio
import hashlib
import pathlib
import re
import sys
from typing import List, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
AUDIO_DIR = DOCS_DIR / "audio"

VOICES = {
    "zh": ("zh-CN-YunxiNeural", "+5%"),
    "en": ("en-US-AndrewMultilingualNeural", "+3%"),
}


def md_to_broadcast_script(md_text: str, lang: str, date_str: str) -> str:
    """Transforms visual Markdown into smooth, natural spoken radio prose."""
    # 1. Strip YAML frontmatter
    body = md_text
    if body.startswith("---\n"):
        end = body.find("\n---\n", 4)
        if end != -1:
            body = body[end + 5:]

    lines_out: List[str] = []
    if lang == "zh":
        lines_out.append(f"欢迎收听 Daily 每日早报，今天是 {date_str}。下面为您播报今日马来西亚与全球重点新闻。")
    else:
        lines_out.append(f"Welcome to Daily. Today is {date_str}. Here is your Malaysia and World news briefing.")

    in_fast_wire = False
    for raw_line in body.splitlines():
        s = raw_line.strip()
        if not s:
            continue

        # Skip pure image lines, table separator lines, horizontal rules, and nav header links
        if s.startswith("![") or re.match(r"^-{3,}$", s):
            continue
        if "Read English Edition" in s or "阅读中文完整版" in s:
            continue
        if s.startswith("<sub>") or "Spot an Error" in s or "发现错误或想投稿" in s or "发现本文有任何事实疏漏" in s:
            continue
        if "Legal & Fair-Dealing Disclaimer" in s or "法律与合理使用免责声明" in s:
            break

        # Stop before the 37-line Fast-Wire raw link index at the bottom so audio stays tight & engaging
        if "Fast-Wire Index" in s or "今日快讯全录" in s:
            in_fast_wire = True
            if lang == "zh":
                lines_out.append("此外，今日快讯全录还收录了三十余条国内外即时动态，欢迎在 Daily 应用内点击原文阅读。")
            else:
                lines_out.append("Plus, over thirty additional fast-wire headlines are available to read with direct links inside the Daily app.")
            continue
        if in_fast_wire:
            continue

        # Skip markdown pipe tables (hard to listen to raw table cells read aloud)
        if s.startswith("|") and s.endswith("|"):
            continue

        # Skip GitHub alert markers `> [!TIP]`
        if re.match(r"^>\s*\[!(TIP|NOTE|IMPORTANT|WARNING|CAUTION)\]", s, re.I):
            continue
        s = re.sub(r"^>\s?", "", s)

        # Clean Markdown formatting into plain spoken words
        # Convert `[label](url)` -> `label`
        s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        # Strip headings `#`, bold `**`, italic `*`, HTML tags `<br>`, and decorative emojis
        s = re.sub(r"^#{1,4}\s*", "", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("**", "").replace("*", "")
        # Remove arrow symbols & excess punctuation
        s = s.replace("->", "，").replace("｜", "，")
        # Strip leading emojis / bullets cleanly
        s = re.sub(r"^[\-\•]\s*", "", s)
        s = re.sub(
            r"[\U0001F300-\U0001FAFF\u2600-\u27BF\U0001F1E6-\U0001F1FF]+",
            "",
            s,
        )
        s = re.sub(r"\s+", " ", s).strip()

        if len(s) < 3:
            continue

        # Ensure sentence ends with natural pause punctuation
        if s[-1] not in ".!?。！？；;:：":
            s += "。" if lang == "zh" else "."
        lines_out.append(s)

    if lang == "zh":
        lines_out.append("以上就是今天的 Daily 每日早报，感谢收听，祝您今天顺心。")
    else:
        lines_out.append("That concludes today's Daily briefing. Thanks for listening, and have a great day.")

    return "\n".join(lines_out)


async def synthesize_one(md_path: pathlib.Path, lang: str) -> Tuple[str, bool]:
    import edge_tts  # type: ignore

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    stem = md_path.stem  # e.g. 2026-12-26-zh
    date_str = stem[:10]
    mp3_path = AUDIO_DIR / f"{stem}.mp3"
    hash_path = AUDIO_DIR / f"{stem}.sha256"

    raw_md = md_path.read_text(encoding="utf-8")
    script_text = md_to_broadcast_script(raw_md, lang, date_str)
    digest = hashlib.sha256(script_text.encode("utf-8")).hexdigest()[:24]

    if mp3_path.exists() and hash_path.exists():
        if hash_path.read_text(encoding="utf-8").strip() == digest and mp3_path.stat().st_size > 10_000:
            return f"{mp3_path.name}: up-to-date (skipped)", False

    voice, rate = VOICES[lang]
    communicate = edge_tts.Communicate(text=script_text, voice=voice, rate=rate)
    await communicate.save(str(mp3_path))
    hash_path.write_text(digest + "\n", encoding="utf-8")
    size_mb = round(mp3_path.stat().st_size / (1024 * 1024), 2)
    return f"{mp3_path.name}: generated ({size_mb} MB, voice={voice})", True


async def run_all(limit: int = 3) -> None:
    en_files = sorted(DOCS_DIR.glob("*-en.md"), reverse=True)
    zh_files = sorted(DOCS_DIR.glob("*-zh.md"), reverse=True)
    if "--all" not in sys.argv:
        en_files = en_files[:limit]
        zh_files = zh_files[:limit]

    tasks = []
    for f in zh_files:
        tasks.append(synthesize_one(f, "zh"))
    for f in en_files:
        tasks.append(synthesize_one(f, "en"))

    for coro in asyncio.as_completed(tasks):
        msg, _ = await coro
        print(msg)


def main() -> None:
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        print("ERROR: 'edge-tts' is not installed. Run: pip3 install edge-tts", file=sys.stderr)
        sys.exit(1)
    asyncio.run(run_all())


if __name__ == "__main__":
    main()
