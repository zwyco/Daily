#!/usr/bin/env python3
"""Studio Neural News-Anchor Audio Generator (`docs/audio/YYYY-MM-DD-{en,zh}.mp3`).

Two-Tier Bulletproof Neural Broadcast Architecture (Zero API Keys, Zero Robotic TTS):
  1. Primary Studio Engine — Chunked Microsoft Edge Neural Voices (`edge-tts`):
     - Chinese Voice: `zh-CN-YunxiNeural` (Warm, authoritative male news anchor)
     - English Voice: `en-US-AndrewMultilingualNeural` (Clear international anchor)
     - Works in ~25 seconds on home/office residential networks (Mac or Ubuntu desktop).
  2. Automatic Cloud-IP Engine — Multi-Core FP32 `Kokoro-82M` Neural ONNX (`kokoro-onnx`):
     - When running on GitHub Actions (where Microsoft blocks Azure datacenter IPs),
       automatically switches to FP32 `Kokoro-82M` across parallel worker processes
       with custom ONNX Runtime AVX2 thread tuning and bilingual Chinese+English G2P
       (`misaki[zh]` + `espeak-ng` callback so Malaysian terms like KLCI, BNM, RM,
       SPRM, and RON95 are pronounced naturally inside Mandarin broadcasts).

CLI Options:
  python3 scripts/generate_audio.py                 # Latest 3 editions (both zh & en)
  python3 scripts/generate_audio.py --lang zh       # Only Chinese editions
  python3 scripts/generate_audio.py --lang en       # Only English editions
  python3 scripts/generate_audio.py --all           # All editions in docs/
"""
import argparse
import asyncio
import concurrent.futures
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
KOKORO_CACHE = pathlib.Path(
    os.environ.get("DAILY_KOKORO_CACHE", str(pathlib.Path(tempfile.gettempdir()) / "daily_kokoro_models"))
)

EDGE_VOICES = {
    "zh": ("zh-CN-YunxiNeural", "+5%"),
    "en": ("en-US-AndrewMultilingualNeural", "+3%"),
}

# Full-precision FP32 ONNX runs native x86 AVX2 SIMD without INT8 dequantization overhead
KOKORO_RELEASE_BASE = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
)
KOKORO_ASSETS = {
    "en": ("kokoro-v1.0.onnx", "voices-v1.0.bin"),
    "zh": ("kokoro-v1.1-zh.onnx", "voices-v1.1-zh.bin"),
}


def log(msg: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    print(f"[{stamp}] {msg}", flush=True)


def md_to_broadcast_script(md_text: str, lang: str, date_str: str) -> str:
    """Transforms visual Markdown into clean, natural spoken radio prose."""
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
            or "click any headline to read" in s.lower()
            or "每条标题直达该新闻" in s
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

        # Unescape Markdown literal dollars `\$` -> `$` and strip photo license credits
        s = s.replace(r"\$", "$")
        s = re.sub(r"\([^)]*Wikimedia Commons[^)]*\)", "", s, flags=re.I)
        s = re.sub(r"（[^）]*Wikimedia Commons[^）]*）", "", s, flags=re.I)

        # Strip Markdown links/images/formatting into spoken text
        s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"^#{1,4}\s*", "", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("**", "").replace("*", "")
        sep = "，" if lang == "zh" else ", "
        s = s.replace("->", sep).replace("→", sep).replace("｜", sep)
        s = re.sub(r"^[\-\•]\s*", "", s)
        s = re.sub(
            r"[\U0001F300-\U0001FAFF\u2600-\u27BF\U0001F1E6-\U0001F1FF\uFE0F\u200D]+",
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

        if len(line) > max_chars:
            parts = [
                p.strip()
                for p in re.split(r"(?<=[。！？.!?;；])\s*", line)
                if p.strip()
            ]
        else:
            parts = [line]

        for part in parts:
            while len(part) > max_chars:
                head, part = part[:max_chars], part[max_chars:]
                if buf:
                    chunks.append(" ".join(buf))
                    buf, buf_len = [], 0
                chunks.append(head)

            if buf and buf_len + len(part) + 1 > max_chars:
                chunks.append(" ".join(buf))
                buf, buf_len = [part], len(part)
            else:
                buf.append(part)
                buf_len += len(part) + 1

    if buf:
        chunks.append(" ".join(buf))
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
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(input_files[0]),
                "-ac", "1", "-ar", "24000", "-b:a", "32k",
                str(out_mp3),
            ]
        else:
            concat_list = td_path / "concat.txt"
            concat_list.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in input_files) + "\n",
                encoding="utf-8",
            )
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-ac", "1", "-ar", "24000", "-b:a", "32k",
                str(out_mp3),
            ]
        subprocess.run(cmd, check=True, timeout=180)


# ============================================================================
# TIER 1: CHUNKED MICROSOFT EDGE NEURAL ANCHOR (`edge-tts`)
# ============================================================================


async def probe_edge_tts() -> bool:
    if os.environ.get("DAILY_FORCE_KOKORO") == "1":
        log("DAILY_FORCE_KOKORO=1 set; using Tier 2 Kokoro-82M Studio Engine directly.")
        return False
    try:
        import edge_tts  # type: ignore
    except ImportError:
        log("edge-tts not installed; moving to Tier 2 Kokoro-82M engine.")
        return False

    with tempfile.TemporaryDirectory() as td:
        probe_out = pathlib.Path(td) / "probe.mp3"
        try:
            comm = edge_tts.Communicate(
                text="Daily studio audio check.",
                voice="en-US-AndrewMultilingualNeural",
            )
            await asyncio.wait_for(comm.save(str(probe_out)), timeout=10.0)
            if probe_out.exists() and probe_out.stat().st_size > 500:
                log("Tier 1 Edge Neural TTS probe succeeded.")
                return True
        except Exception as exc:
            log(f"Tier 1 Edge Neural TTS unavailable on this IP ({type(exc).__name__}); switching to Tier 2 Kokoro-82M.")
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
                        await asyncio.wait_for(comm.save(str(dest)), timeout=25.0)
                        if dest.exists() and dest.stat().st_size > 200:
                            return
                        raise RuntimeError("Empty audio chunk")
                    except Exception as exc:
                        last_err = exc
                        await asyncio.sleep(1.2 * attempt)
                raise RuntimeError(f"Chunk {idx + 1} failed: {last_err}")

        await asyncio.gather(
            *(_run_chunk(i, c, chunk_paths[i]) for i, c in enumerate(chunks))
        )
        master_mp3_with_ffmpeg(chunk_paths, out_mp3)

    return voice


# ============================================================================
# TIER 2: MULTI-PROCESS FP32 KOKORO-82M NEURAL STUDIO ENGINE (`kokoro-onnx`)
# ============================================================================

_WORKER_STATE = {}


def ensure_kokoro_ready(langs: List[str]) -> None:
    if sys.platform.startswith("linux") and not shutil.which("espeak-ng"):
        sudo_prefix = ["sudo"] if shutil.which("sudo") and os.geteuid() != 0 else []
        subprocess.run([*sudo_prefix, "apt-get", "update", "-qq"], check=True, timeout=120)
        subprocess.run(
            [*sudo_prefix, "apt-get", "install", "-y", "-qq", "espeak-ng", "libsndfile1", "ffmpeg"],
            check=True,
            timeout=180,
        )

    try:
        import kokoro_onnx  # noqa: F401
        import onnxruntime  # noqa: F401
        import soundfile  # noqa: F401
        if "zh" in langs:
            from misaki import zh as _zh  # noqa: F401
    except ImportError:
        pkgs = ["kokoro-onnx", "onnxruntime", "soundfile", "numpy"]
        if "zh" in langs:
            pkgs.append("misaki[zh]")
        log(f"Installing Tier 2 neural packages: {', '.join(pkgs)}...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "--upgrade", *pkgs],
            check=True,
            timeout=300,
        )

    KOKORO_CACHE.mkdir(parents=True, exist_ok=True)
    for lang in set(langs):
        onnx_name, bin_name = KOKORO_ASSETS[lang]
        for fname in (onnx_name, bin_name):
            dest = KOKORO_CACHE / fname
            if not dest.exists() or dest.stat().st_size < 1_000_000:
                url = f"{KOKORO_RELEASE_BASE}/{fname}"
                log(f"Downloading {fname} into {KOKORO_CACHE}...")
                urllib.request.urlretrieve(url, str(dest))


def _pick_kokoro_voice(kokoro_obj, lang: str) -> str:
    if hasattr(kokoro_obj, "get_voices"):
        available = list(kokoro_obj.get_voices())
    elif hasattr(kokoro_obj, "voices"):
        available = list(kokoro_obj.voices.keys())
    else:
        available = []

    preferred = (
        ["zm_009", "zm_010", "zm_yunxi", "zm_yunjian", "zf_001", "zf_xiaoxiao"]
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
    return available[0] if available else ("zm_009" if lang == "zh" else "am_michael")


def _init_kokoro_worker(lang: str, intra_threads: int, model_dir: str) -> None:
    """Initializes a dedicated FP32 AVX2 ONNX session inside each worker process."""
    os.environ["OMP_NUM_THREADS"] = str(intra_threads)
    os.environ["MKL_NUM_THREADS"] = str(intra_threads)

    import onnxruntime as ort  # type: ignore
    from kokoro_onnx import Kokoro  # type: ignore

    onnx_name, bin_name = KOKORO_ASSETS[lang]
    onnx_path = str(pathlib.Path(model_dir) / onnx_name)
    bin_path = str(pathlib.Path(model_dir) / bin_name)

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = intra_threads
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

    sess = ort.InferenceSession(onnx_path, sess_options=opts, providers=["CPUExecutionProvider"])
    if hasattr(Kokoro, "from_session"):
        kokoro = Kokoro.from_session(sess, bin_path)
    else:
        kokoro = Kokoro(onnx_path, bin_path)

    voice = _pick_kokoro_voice(kokoro, lang)
    zh_g2p = None
    if lang == "zh":
        from misaki import zh  # type: ignore

        def _en_cb(word: str) -> str:
            try:
                if hasattr(kokoro, "tokenizer") and hasattr(kokoro.tokenizer, "phonemize"):
                    return str(kokoro.tokenizer.phonemize(word, lang="en-us")).strip()
            except Exception:
                pass
            return ""

        try:
            zh_g2p = zh.ZHG2P(version="1.1", en_callable=_en_cb)
        except TypeError:
            zh_g2p = zh.ZHG2P(version="1.1")

    _WORKER_STATE["kokoro"] = kokoro
    _WORKER_STATE["voice"] = voice
    _WORKER_STATE["lang"] = lang
    _WORKER_STATE["zh_g2p"] = zh_g2p


def _kokoro_worker_batch(args: Tuple[int, List[str], str]) -> Tuple[int, str, str, int]:
    """Synthesizes a slice of sentences inside a worker process and writes a WAV shard."""
    shard_idx, sentences, out_wav_str = args
    import numpy as np  # type: ignore
    import soundfile as sf  # type: ignore

    kokoro = _WORKER_STATE["kokoro"]
    voice = _WORKER_STATE["voice"]
    lang = _WORKER_STATE["lang"]
    zh_g2p = _WORKER_STATE["zh_g2p"]

    segments = []
    sr = 24000
    done = 0
    for sent in sentences:
        text = sent.replace("\n", " ").strip()
        if not text:
            continue
        try:
            if lang == "zh" and zh_g2p is not None:
                g2p_out = zh_g2p(text)
                phonemes = g2p_out[0] if isinstance(g2p_out, tuple) else g2p_out
                phonemes_str = str(phonemes).replace("❓", "").strip()
                if not phonemes_str:
                    continue
                samples, sr = kokoro.create(
                    phonemes_str,
                    voice=voice,
                    speed=1.06,
                    is_phonemes=True,
                )
            else:
                samples, sr = kokoro.create(
                    text,
                    voice=voice,
                    speed=1.05,
                    lang="en-us",
                )
            if samples is not None and len(samples) > 0:
                segments.append(samples)
                segments.append(np.zeros(int(sr * 0.18), dtype=np.float32))
                done += 1
        except Exception as exc:
            print(f"[shard-{shard_idx}] warning skipping segment: {exc}", flush=True)

    if segments:
        sf.write(out_wav_str, np.concatenate(segments), sr)
    return shard_idx, out_wav_str, voice, done


def synthesize_with_kokoro(
    script_text: str, lang: str, out_mp3: pathlib.Path
) -> str:
    ensure_kokoro_ready([lang])

    # Larger sentence groups (~150 chars ZH / ~300 chars EN) halve ONNX forward-pass overhead
    # while staying safely inside Kokoro's 510-phoneme context limit
    max_len = 150 if lang == "zh" else 300
    sentences = split_into_chunks(script_text, max_chars=max_len)

    cpu_total = os.cpu_count() or 4
    num_workers = 2 if cpu_total >= 4 and len(sentences) >= 8 else 1
    intra_threads = max(1, cpu_total // num_workers)

    log(
        f"[{out_mp3.name}] Tier 2 FP32 Kokoro-82M: synthesizing {len(sentences)} segments "
        f"across {num_workers} parallel worker(s) ({intra_threads} threads each)..."
    )

    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        # Interleave or slice sentences cleanly into contiguous shards so concatenation stays in order
        shard_size = (len(sentences) + num_workers - 1) // num_workers
        tasks = []
        for s_idx in range(num_workers):
            sub = sentences[s_idx * shard_size : (s_idx + 1) * shard_size]
            if not sub:
                continue
            wav_p = str(td_path / f"shard_{s_idx:02d}.wav")
            tasks.append((s_idx, sub, wav_p))

        results = []
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=num_workers,
            initializer=_init_kokoro_worker,
            initargs=(lang, intra_threads, str(KOKORO_CACHE)),
        ) as pool:
            futs = [pool.submit(_kokoro_worker_batch, t) for t in tasks]
            for fut in concurrent.futures.as_completed(futs):
                s_idx, wav_str, voice, count = fut.result()
                log(f"[{out_mp3.name}]   worker shard {s_idx + 1}/{len(tasks)} finished ({count} segments, voice={voice})")
                results.append((s_idx, pathlib.Path(wav_str), voice))

        results.sort(key=lambda r: r[0])
        valid_wavs = [r[1] for r in results if r[1].exists() and r[1].stat().st_size > 1000]
        if not valid_wavs:
            raise RuntimeError(f"Kokoro produced 0 valid audio shards for {out_mp3.name}")

        used_voice = results[0][2]
        master_mp3_with_ffmpeg(valid_wavs, out_mp3)

    return f"kokoro:{used_voice}"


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
            log(f"[{mp3_path.name}] Tier 1 Edge-TTS failed ({exc}); falling back to Tier 2 Kokoro-82M...")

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


async def run_pipeline(lang_filter: str, run_all_editions: bool, limit: int = 3) -> None:
    targets: List[Tuple[pathlib.Path, str]] = []
    if lang_filter in ("all", "zh"):
        zh_files = sorted(DOCS_DIR.glob("*-zh.md"), reverse=True)
        if not run_all_editions:
            zh_files = zh_files[:limit]
        targets.extend((f, "zh") for f in zh_files)

    if lang_filter in ("all", "en"):
        en_files = sorted(DOCS_DIR.glob("*-en.md"), reverse=True)
        if not run_all_editions:
            en_files = en_files[:limit]
        targets.extend((f, "en") for f in en_files)

    if not targets:
        log("No matching Markdown editions found in docs/.")
        return

    edge_ok = await probe_edge_tts()

    for md_path, lang in targets:
        msg, _ = await synthesize_edition(md_path, lang, edge_ok=edge_ok)
        log(msg)

    # Auto-prune MP3 files older than latest 7 editions so GitHub repo storage stays <100 MB forever!
    keep_dates = {
        f.name[:10]
        for f in sorted(DOCS_DIR.glob("*-en.md"), reverse=True)[:7]
    }
    if keep_dates and AUDIO_DIR.exists() and not run_all_editions:
        for old_file in AUDIO_DIR.glob("20*"):
            if old_file.name[:10] not in keep_dates:
                log(f"Pruning older audio (>7 editions old) to save repo storage: {old_file.name}")
                old_file.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Studio Neural News-Anchor Audio Generator")
    parser.add_argument("--lang", choices=["all", "zh", "en"], default="all")
    parser.add_argument("--all", action="store_true", help="Synthesize all archive editions")
    args = parser.parse_args()
    asyncio.run(run_pipeline(lang_filter=args.lang, run_all_editions=args.all))


if __name__ == "__main__":
    main()
