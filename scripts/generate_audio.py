#!/usr/bin/env python3
"""Studio Neural News-Anchor Audio Generator (`docs/audio/YYYY-MM-DD-{en,zh}.mp3`).

Two-Tier Bulletproof Neural Broadcast Architecture (Zero API Keys, Zero Robotic TTS):
  1. Primary Studio Engine — Chunked Microsoft Edge Neural Voices (`edge-tts`):
     - Chinese Voice: `zh-CN-YunxiNeural` (Warm, authoritative male news anchor)
     - English Voice: `en-US-AndrewMultilingualNeural` (Clear international anchor)
     - Splits long 82-story newspapers into clean ~900–1,300 char paragraph chunks,
       synthesizes 4 chunks concurrently with strict per-chunk timeouts & retries,
       and masters into a seek-accurate 24 kHz mono 32 kbps MP3 via `ffmpeg`.
  2. Automatic Cloud-IP Fallback — Open-Weight `Kokoro-82M` Neural ONNX (`kokoro-onnx`):
     - If Microsoft throttles or blocks a datacenter runner IP (HTTP 403 / timeout),
       automatically bootstraps `kokoro-onnx` (`kokoro-v1.0.int8.onnx` for English +
       `kokoro-v1.1-zh.int8.onnx` & `misaki[zh]` for Mandarin) on CPU so every
       commit ALWAYS produces genuine human-grade neural anchor MP3s.

Smart Incremental Caching:
  Stores a `.sha256` script digest alongside each `.mp3` so unchanged past editions
  are skipped in milliseconds—only new or edited `.md` files are synthesized.
"""
import asyncio
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from typing import List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
AUDIO_DIR = DOCS_DIR / "audio"
KOKORO_CACHE = pathlib.Path(tempfile.gettempdir()) / "daily_kokoro_models"

EDGE_VOICES = {
    "zh": ("zh-CN-YunxiNeural", "+5%"),
    "en": ("en-US-AndrewMultilingualNeural", "+3%"),
}

KOKORO_RELEASE_BASE = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
)
KOKORO_ASSETS = {
    "en": ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin"),
    "zh": ("kokoro-v1.1-zh.int8.onnx", "voices-v1.1-zh.bin"),
}


def log(msg: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    print(f"[{stamp}] {msg}", flush=True)


def md_to_broadcast_script(md_text: str, lang: str, date_str: str) -> str:
    """Transforms visual Markdown into smooth, natural spoken radio prose."""
    body = md_text
    if body.startswith("---\n"):
        end = body.find("\n---\n", 4)
        if end != -1:
            body = body[end + 5:]

    lines_out: List[str] = []
    if lang == "zh":
        lines_out.append(
            f"欢迎收听 Daily 每日早报，今天是 {date_str}。下面为您播报今日马来西亚与全球重点新闻。"
        )
    else:
        lines_out.append(
            f"Welcome to Daily. Today is {date_str}. Here is your Malaysia and World news briefing."
        )

    in_fast_wire = False
    for raw_line in body.splitlines():
        s = raw_line.strip()
        if not s:
            continue

        if s.startswith("![") or re.match(r"^-{3,}$", s):
            continue
        if "Read English Edition" in s or "阅读中文完整版" in s:
            continue
        if (
            s.startswith("<sub>")
            or "Spot an Error" in s
            or "发现错误或想投稿" in s
            or "发现本文有任何事实疏漏" in s
        ):
            continue
        if "Legal & Fair-Dealing Disclaimer" in s or "法律与合理使用免责声明" in s:
            break

        if "Fast-Wire Index" in s or "今日快讯全录" in s:
            in_fast_wire = True
            if lang == "zh":
                lines_out.append(
                    "此外，今日快讯全录还收录了三十余条国内外即时动态，欢迎在 Daily 应用内点击原文阅读。"
                )
            else:
                lines_out.append(
                    "Plus, over thirty additional fast-wire headlines are available to read with direct links inside the Daily app."
                )
            continue
        if in_fast_wire:
            continue

        if s.startswith("|") and s.endswith("|"):
            continue

        if re.match(r"^>\s*\[!(TIP|NOTE|IMPORTANT|WARNING|CAUTION)\]", s, re.I):
            continue
        s = re.sub(r"^>\s?", "", s)

        # Strip Markdown links/images/formatting into spoken text
        s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"^#{1,4}\s*", "", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("**", "").replace("*", "")
        s = s.replace("->", "，").replace("｜", "，")
        s = re.sub(r"^[\-\•]\s*", "", s)
        s = re.sub(
            r"[\U0001F300-\U0001FAFF\u2600-\u27BF\U0001F1E6-\U0001F1FF]+",
            "",
            s,
        )
        s = re.sub(r"\s+", " ", s).strip()

        if len(s) < 3:
            continue

        if s[-1] not in ".!?。！？；;:：":
            s += "。" if lang == "zh" else "."
        lines_out.append(s)

    if lang == "zh":
        lines_out.append("以上就是今天的 Daily 每日早报，感谢收听，祝您今天顺心。")
    else:
        lines_out.append(
            "That concludes today's Daily briefing. Thanks for listening, and have a great day."
        )

    return "\n".join(lines_out)


def split_into_chunks(script_text: str, max_chars: int) -> List[str]:
    """Splits script lines into clean paragraph/sentence chunks <= max_chars."""
    chunks: List[str] = []
    buf: List[str] = []
    buf_len = 0

    for line in script_text.splitlines():
        line = line.strip()
        if not line:
            continue

        # If a single paragraph exceeds max_chars, split on sentence boundaries
        if len(line) > max_chars:
            parts = [
                p.strip()
                for p in re.split(r"(?<=[。！？.!?;；])\s*", line)
                if p.strip()
            ]
        else:
            parts = [line]

        for part in parts:
            # Hard-slice any ultra-long unpunctuated run so no chunk ever overflows
            while len(part) > max_chars:
                head, part = part[:max_chars], part[max_chars:]
                if buf:
                    chunks.append("\n".join(buf))
                    buf, buf_len = [], 0
                chunks.append(head)

            if buf and buf_len + len(part) + 1 > max_chars:
                chunks.append("\n".join(buf))
                buf, buf_len = [part], len(part)
            else:
                buf.append(part)
                buf_len += len(part) + 1

    if buf:
        chunks.append("\n".join(buf))
    return chunks


def master_mp3_with_ffmpeg(input_files: List[pathlib.Path], out_mp3: pathlib.Path) -> None:
    """Concatenates chunk audio files & masters to seek-accurate 24kHz mono 32kbps MP3."""
    if not shutil.which("ffmpeg"):
        if len(input_files) == 1 and input_files[0].suffix.lower() == ".mp3":
            shutil.copyfile(input_files[0], out_mp3)
            return
        with out_mp3.open("wb") as w:
            for p in input_files:
                w.write(p.read_bytes())
        return

    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        if len(input_files) == 1:
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(input_files[0]),
                "-ac",
                "1",
                "-ar",
                "24000",
                "-b:a",
                "32k",
                str(out_mp3),
            ]
        else:
            concat_list = td_path / "concat.txt"
            concat_list.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in input_files) + "\n",
                encoding="utf-8",
            )
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-ac",
                "1",
                "-ar",
                "24000",
                "-b:a",
                "32k",
                str(out_mp3),
            ]
        subprocess.run(cmd, check=True, timeout=180)


# ============================================================================
# TIER 1: CHUNKED MICROSOFT EDGE NEURAL ANCHOR (`edge-tts`)
# ============================================================================


async def probe_edge_tts() -> bool:
    """Fast 12-second pre-flight check to verify Edge Neural WebSocket reachability."""
    try:
        import edge_tts  # type: ignore
    except ImportError:
        log("edge-tts package not installed; moving to Tier 2 Kokoro Neural engine.")
        return False

    with tempfile.TemporaryDirectory() as td:
        probe_out = pathlib.Path(td) / "probe.mp3"
        try:
            comm = edge_tts.Communicate(
                text="Daily studio audio check.",
                voice="en-US-AndrewMultilingualNeural",
            )
            await asyncio.wait_for(comm.save(str(probe_out)), timeout=12.0)
            ok = probe_out.exists() and probe_out.stat().st_size > 500
            if ok:
                log("Tier 1 Edge Neural TTS probe succeeded.")
                return True
        except Exception as exc:
            log(f"Tier 1 Edge Neural TTS probe failed ({type(exc).__name__}: {exc}).")
    return False


async def synthesize_with_edge_tts(
    script_text: str, lang: str, out_mp3: pathlib.Path
) -> str:
    import edge_tts  # type: ignore

    voice, rate = EDGE_VOICES[lang]
    max_chars = 850 if lang == "zh" else 1300
    chunks = split_into_chunks(script_text, max_chars=max_chars)
    log(f"[{out_mp3.name}] Tier 1 Edge-TTS ({voice}): synthesizing {len(chunks)} chunks...")

    sem = asyncio.Semaphore(4)
    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        chunk_paths = [td_path / f"chunk_{i:04d}.mp3" for i in range(len(chunks))]

        async def _run_chunk(idx: int, text: str, dest: pathlib.Path) -> None:
            async with sem:
                last_err: Optional[Exception] = None
                for attempt in range(1, 4):
                    try:
                        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
                        await asyncio.wait_for(comm.save(str(dest)), timeout=28.0)
                        if dest.exists() and dest.stat().st_size > 200:
                            if (idx + 1) % 5 == 0 or (idx + 1) == len(chunks):
                                log(
                                    f"[{out_mp3.name}]   chunk {idx + 1}/{len(chunks)} ready"
                                )
                            return
                        raise RuntimeError("Empty audio chunk returned")
                    except Exception as exc:
                        last_err = exc
                        log(
                            f"[{out_mp3.name}]   chunk {idx + 1} attempt {attempt}/3 error: {exc}"
                        )
                        await asyncio.sleep(1.5 * attempt)
                raise RuntimeError(
                    f"Chunk {idx + 1}/{len(chunks)} failed after 3 attempts: {last_err}"
                )

        await asyncio.gather(
            *(_run_chunk(i, c, chunk_paths[i]) for i, c in enumerate(chunks))
        )
        master_mp3_with_ffmpeg(chunk_paths, out_mp3)

    return voice


# ============================================================================
# TIER 2: AUTOMATIC OPEN-WEIGHT KOKORO-82M NEURAL ONNX ENGINE (`kokoro-onnx`)
# ============================================================================

_KOKORO_BOOTSTRAPPED = False
_KOKORO_INSTANCES = {}


def ensure_kokoro_ready() -> None:
    """Lazily installs kokoro-onnx + misaki + espeak-ng ONLY when Tier 2 is needed."""
    global _KOKORO_BOOTSTRAPPED
    if _KOKORO_BOOTSTRAPPED:
        return

    log("Bootstrapping Tier 2 Open-Weight Kokoro-82M Neural Studio Engine...")
    if sys.platform.startswith("linux") and not shutil.which("espeak-ng"):
        sudo_prefix = ["sudo"] if shutil.which("sudo") and os.geteuid() != 0 else []
        subprocess.run(
            [*sudo_prefix, "apt-get", "update", "-qq"],
            check=True,
            timeout=120,
        )
        subprocess.run(
            [
                *sudo_prefix,
                "apt-get",
                "install",
                "-y",
                "-qq",
                "espeak-ng",
                "libsndfile1",
                "ffmpeg",
            ],
            check=True,
            timeout=180,
        )

    try:
        import kokoro_onnx  # noqa: F401
        import soundfile  # noqa: F401
        from misaki import zh as _zh  # noqa: F401
    except ImportError:
        log("Installing kokoro-onnx, soundfile, and misaki[zh]...")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-q",
                "--upgrade",
                "kokoro-onnx",
                "soundfile",
                "numpy",
                "misaki[zh]",
            ],
            check=True,
            timeout=300,
        )

    KOKORO_CACHE.mkdir(parents=True, exist_ok=True)
    for _lang, (onnx_name, bin_name) in KOKORO_ASSETS.items():
        for fname in (onnx_name, bin_name):
            dest = KOKORO_CACHE / fname
            if not dest.exists() or dest.stat().st_size < 100_000:
                url = f"{KOKORO_RELEASE_BASE}/{fname}"
                log(f"Downloading {fname} from GitHub Releases...")
                urllib.request.urlretrieve(url, str(dest))

    _KOKORO_BOOTSTRAPPED = True
    log("Tier 2 Kokoro-82M Neural Studio Engine ready.")


def pick_kokoro_voice(kokoro_obj, lang: str) -> str:
    if hasattr(kokoro_obj, "get_voices"):
        available = list(kokoro_obj.get_voices())
    elif hasattr(kokoro_obj, "voices"):
        available = list(kokoro_obj.voices.keys())
    else:
        available = []

    preferred = (
        ["zm_yunxi", "zm_yunjian", "zm_009", "zm_010", "zf_xiaoxiao", "zf_001"]
        if lang == "zh"
        else ["am_michael", "am_adam", "am_fenrir", "af_heart", "af_bella"]
    )
    for cand in preferred:
        if cand in available:
            return cand
    prefix = "zm_" if lang == "zh" else "am_"
    for v in available:
        if v.startswith(prefix):
            return v
    return available[0] if available else ("zf_001" if lang == "zh" else "am_michael")


def synthesize_with_kokoro(
    script_text: str, lang: str, out_mp3: pathlib.Path
) -> str:
    ensure_kokoro_ready()
    import numpy as np  # type: ignore
    import soundfile as sf  # type: ignore
    from kokoro_onnx import Kokoro  # type: ignore

    onnx_name, bin_name = KOKORO_ASSETS[lang]
    if lang not in _KOKORO_INSTANCES:
        _KOKORO_INSTANCES[lang] = Kokoro(
            str(KOKORO_CACHE / onnx_name),
            str(KOKORO_CACHE / bin_name),
        )
    kokoro = _KOKORO_INSTANCES[lang]
    voice = pick_kokoro_voice(kokoro, lang)

    zh_g2p = None
    if lang == "zh":
        from misaki import zh  # type: ignore

        try:
            zh_g2p = zh.ZHG2P(version="1.1")
        except TypeError:
            zh_g2p = zh.ZHG2P()

    # Keep sentences comfortably inside Kokoro's 510-phoneme context window
    max_len = 80 if lang == "zh" else 220
    sentences = split_into_chunks(script_text, max_chars=max_len)
    log(
        f"[{out_mp3.name}] Tier 2 Kokoro-82M ({voice}): synthesizing {len(sentences)} sentences..."
    )

    audio_segments = []
    sample_rate = 24000

    for idx, sent in enumerate(sentences):
        sent_clean = sent.replace("\n", " ").strip()
        if not sent_clean:
            continue
        try:
            if lang == "zh" and zh_g2p is not None:
                g2p_out = zh_g2p(sent_clean)
                phonemes = g2p_out[0] if isinstance(g2p_out, tuple) else g2p_out
                if not phonemes or not str(phonemes).strip():
                    continue
                samples, sr = kokoro.create(
                    str(phonemes),
                    voice=voice,
                    speed=1.05,
                    is_phonemes=True,
                )
            else:
                samples, sr = kokoro.create(
                    sent_clean,
                    voice=voice,
                    speed=1.04,
                    lang="en-us",
                )
            sample_rate = sr
            if samples is not None and len(samples) > 0:
                audio_segments.append(samples)
                # Natural 200ms anchor breath pause between sentences
                audio_segments.append(np.zeros(int(sr * 0.20), dtype=np.float32))
        except Exception as exc:
            log(f"[{out_mp3.name}]   warning skipping sentence {idx + 1}: {exc}")

        if (idx + 1) % 25 == 0 or (idx + 1) == len(sentences):
            log(f"[{out_mp3.name}]   sentence {idx + 1}/{len(sentences)} synthesized")

    if not audio_segments:
        raise RuntimeError(f"Kokoro generated 0 audio segments for {out_mp3.name}")

    full_audio = np.concatenate(audio_segments)
    with tempfile.TemporaryDirectory() as td:
        wav_path = pathlib.Path(td) / "broadcast.wav"
        sf.write(str(wav_path), full_audio, sample_rate)
        master_mp3_with_ffmpeg([wav_path], out_mp3)

    return f"kokoro:{voice}"


# ============================================================================
# ORCHESTRATOR
# ============================================================================


async def synthesize_edition(
    md_path: pathlib.Path, lang: str, edge_ok: bool
) -> Tuple[str, bool]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    stem = md_path.stem
    date_str = stem[:10]
    mp3_path = AUDIO_DIR / f"{stem}.mp3"
    hash_path = AUDIO_DIR / f"{stem}.sha256"

    raw_md = md_path.read_text(encoding="utf-8")
    script_text = md_to_broadcast_script(raw_md, lang, date_str)
    digest = hashlib.sha256(script_text.encode("utf-8")).hexdigest()[:24]

    if mp3_path.exists() and hash_path.exists():
        if (
            hash_path.read_text(encoding="utf-8").strip() == digest
            and mp3_path.stat().st_size > 25_000
        ):
            return f"{mp3_path.name}: up-to-date (skipped)", False

    t0 = time.time()
    used_voice = ""
    if edge_ok:
        try:
            used_voice = await synthesize_with_edge_tts(script_text, lang, mp3_path)
        except Exception as exc:
            log(
                f"[{mp3_path.name}] Tier 1 Edge-TTS failed ({exc}); falling back to Tier 2 Kokoro-82M..."
            )

    if not used_voice:
        used_voice = await asyncio.to_thread(
            synthesize_with_kokoro, script_text, lang, mp3_path
        )

    hash_path.write_text(digest + "\n", encoding="utf-8")
    elapsed = round(time.time() - t0, 1)
    size_mb = round(mp3_path.stat().st_size / (1024 * 1024), 2)
    return (
        f"{mp3_path.name}: generated ({size_mb} MB in {elapsed}s, voice={used_voice})",
        True,
    )


async def run_all(limit: int = 3) -> None:
    en_files = sorted(DOCS_DIR.glob("*-en.md"), reverse=True)
    zh_files = sorted(DOCS_DIR.glob("*-zh.md"), reverse=True)
    if "--all" not in sys.argv:
        en_files = en_files[:limit]
        zh_files = zh_files[:limit]

    targets: List[Tuple[pathlib.Path, str]] = []
    for f in zh_files:
        targets.append((f, "zh"))
    for f in en_files:
        targets.append((f, "en"))

    if not targets:
        log("No Markdown editions found in docs/.")
        return

    edge_ok = await probe_edge_tts()

    # Process editions sequentially so logs stay crystal-clear and memory stays low
    for md_path, lang in targets:
        msg, _ = await synthesize_edition(md_path, lang, edge_ok=edge_ok)
        log(msg)


def main() -> None:
    asyncio.run(run_all())


if __name__ == "__main__":
    main()
