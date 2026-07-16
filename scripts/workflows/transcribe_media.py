#!/usr/bin/env python3
"""
transcribe_media.py — extracts the audio from a video/audio file and transcribes it with whisper.cpp.

Pipeline (rationale in the plugin README):
  1. ffmpeg  → WAV 16kHz mono PCM (the format whisper.cpp requires)
  2. model   → auto-downloaded to ~/.cache/whisper.cpp/models if missing
  3. whisper-cli (Metal + BLAS on Apple Silicon) → txt + srt + json (timestamped segments)

Defaults to `large-v3-turbo-q5_0`: the full large-v3 encoder with a lightweight decoder
(4 layers) → as fast as small/medium but almost as accurate as large-v3.

Prerequisites: ffmpeg and whisper-cli on the PATH (`brew install ffmpeg whisper-cpp`).

Usage:
  clickup-transcribe "video.mp4"
  clickup-transcribe "video.mp4" --lang it --outdir /path
  clickup-transcribe "audio.m4a" --model large-v3-turbo --json

Output: prints (at the end of the run) a JSON with the produced paths on stdout, e.g.
  {"success": true, "txt": "...", "srt": "...", "json": "...", "duration_s": 4337.0, ...}
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# friendly name → (ggml file, HuggingFace url). Official whisper.cpp repo.
HF_BASE = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main"
MODELS = {
    "tiny": "ggml-tiny.bin",
    "base": "ggml-base.bin",
    "small": "ggml-small.bin",
    "medium": "ggml-medium.bin",
    "large-v3": "ggml-large-v3.bin",
    "large-v3-turbo": "ggml-large-v3-turbo.bin",
    "large-v3-turbo-q5_0": "ggml-large-v3-turbo-q5_0.bin",
    "large-v3-turbo-q8_0": "ggml-large-v3-turbo-q8_0.bin",
}
DEFAULT_MODEL = "large-v3-turbo-q5_0"
MODELS_DIR = Path.home() / ".cache" / "whisper.cpp" / "models"


def die(msg: str, json_out: bool = False) -> None:
    if json_out:
        print(json.dumps({"success": False, "error": msg}, ensure_ascii=False))
    else:
        print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def ensure_tool(name: str, json_out: bool) -> str:
    path = shutil.which(name)
    if not path:
        die(f"'{name}' not found on the PATH. Install whisper.cpp: `brew install whisper-cpp`.", json_out)
    return path


def probe_duration(ffprobe: str, media_path: str) -> float:
    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", media_path],
            capture_output=True, text=True, timeout=60,
        )
        return float(out.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        return 0.0


def ensure_model(model_name: str, json_out: bool) -> Path:
    if model_name not in MODELS:
        die(f"unknown model '{model_name}'. Available: {', '.join(MODELS)}", json_out)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODELS_DIR / MODELS[model_name]
    # already downloaded and not truncated (ggml header + sensible minimum size)
    if model_path.exists() and model_path.stat().st_size > 1_000_000:
        return model_path
    url = f"{HF_BASE}/{MODELS[model_name]}"
    print(f"Downloading the {model_name} model from HuggingFace ({url})...", file=sys.stderr)
    curl = shutil.which("curl")
    if not curl:
        die("curl not found: cannot download the model.", json_out)
    # download to a temp file then atomic rename: never leave a truncated .bin in the cache
    tmp = model_path.with_suffix(model_path.suffix + ".part")
    result = subprocess.run(
        [curl, "-L", "--fail", "--progress-bar", "-o", str(tmp), url]
    )
    if result.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 1_000_000:
        if tmp.exists():
            tmp.unlink()
        die(f"model download failed (curl exit {result.returncode}).", json_out)
    tmp.rename(model_path)
    return model_path


def extract_audio(ffmpeg: str, media_path: str, wav_path: str, json_out: bool) -> None:
    result = subprocess.run(
        [ffmpeg, "-y", "-i", media_path, "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", wav_path],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not os.path.exists(wav_path):
        die(f"audio extraction failed: {result.stderr.strip()[-400:]}", json_out)


def transcribe(whisper_cli: str, model_path: Path, wav_path: str, out_prefix: str,
               lang: str, threads: int, formats: set) -> int:
    cmd = [whisper_cli, "-m", str(model_path), "-f", wav_path, "-l", lang,
           "-t", str(threads), "-pp", "-of", out_prefix]
    if "txt" in formats:
        cmd.append("-otxt")
    if "srt" in formats:
        cmd.append("-osrt")
    if "json" in formats:
        cmd.append("-oj")
    if "vtt" in formats:
        cmd.append("-ovtt")
    # direct stream: the user sees whisper-cli's progress in real time
    return subprocess.run(cmd).returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("media", help="path of the video/audio file")
    ap.add_argument("--lang", default="it", help="language (default it; 'auto' to autodetect)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"whisper.cpp model (default {DEFAULT_MODEL})")
    ap.add_argument("--outdir", default=None, help="output folder (default: next to the media)")
    ap.add_argument("--formats", default="txt,srt,json", help="comma-separated output formats")
    ap.add_argument("--threads", type=int, default=8, help="whisper-cli threads (default 8)")
    ap.add_argument("--keep-wav", action="store_true", help="do not delete the extracted WAV")
    ap.add_argument("--json", action="store_true", help="print only the JSON result on stdout")
    args = ap.parse_args()

    media_path = os.path.abspath(os.path.expanduser(args.media))
    if not os.path.exists(media_path):
        die(f"file not found: {media_path}", args.json)

    ffmpeg = ensure_tool("ffmpeg", args.json)
    ffprobe = shutil.which("ffprobe") or ffmpeg
    whisper_cli = ensure_tool("whisper-cli", args.json)

    outdir = os.path.abspath(os.path.expanduser(args.outdir)) if args.outdir else os.path.dirname(media_path)
    Path(outdir).mkdir(parents=True, exist_ok=True)
    stem = Path(media_path).stem
    out_prefix = os.path.join(outdir, stem)
    formats = {f.strip() for f in args.formats.split(",") if f.strip()}

    duration = probe_duration(ffprobe, media_path)
    model_path = ensure_model(args.model, args.json)

    # WAV in temp (72 min ≈ 138MB): no leftovers next to the video unless asked for
    wav_fd, wav_path = tempfile.mkstemp(suffix=".wav", prefix=f"{stem}-")
    os.close(wav_fd)
    try:
        if not args.json:
            print(f"Extracting the audio from {os.path.basename(media_path)} (duration {duration/60:.1f} min)...", file=sys.stderr)
        extract_audio(ffmpeg, media_path, wav_path, args.json)
        rc = transcribe(whisper_cli, model_path, wav_path, out_prefix, args.lang, args.threads, formats)
        if rc != 0:
            die(f"whisper-cli failed (exit {rc}).", args.json)
    finally:
        if not args.keep_wav and os.path.exists(wav_path):
            os.unlink(wav_path)

    produced = {}
    ext_map = {"txt": ".txt", "srt": ".srt", "json": ".json", "vtt": ".vtt"}
    for fmt in formats:
        candidate = out_prefix + ext_map.get(fmt, f".{fmt}")
        if os.path.exists(candidate):
            produced[fmt] = candidate

    result = {
        "success": True,
        "media": media_path,
        "model": args.model,
        "lang": args.lang,
        "duration_s": round(duration, 1),
        "outdir": outdir,
        "wav_kept": args.keep_wav and os.path.exists(wav_path),
        **produced,
    }
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))


if __name__ == "__main__":
    main()
