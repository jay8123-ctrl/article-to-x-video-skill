#!/usr/bin/env python3
"""Transcribe a narration WAV with faster-whisper and write timing files.

Outputs (in --out-dir, default: the audio file's folder):
  timestamps.json  segments and word-level timestamps from the real speech
  subtitles.srt    one caption per segment (or split into shorter cues)

Example:
  python3 align_subtitles.py voice/take.wav --out-dir voice --language zh --model small

Requires: Python 3.10+, faster-whisper (pip install faster-whisper), and ffmpeg
for decoding (falls back to faster-whisper's own decoder if ffmpeg is missing).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def format_srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    ms_total = int(round(seconds * 1000))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def split_words_into_cues(words: list[dict], max_chars: int) -> list[dict]:
    """Group consecutive words into cues no longer than max_chars characters."""
    cues: list[dict] = []
    current: list[dict] = []
    length = 0
    for w in words:
        wlen = len(w["word"].strip())
        if current and length + wlen > max_chars:
            cues.append({
                "start": current[0]["start"],
                "end": current[-1]["end"],
                "text": "".join(x["word"] for x in current).strip(),
            })
            current, length = [], 0
        current.append(w)
        length += wlen
    if current:
        cues.append({
            "start": current[0]["start"],
            "end": current[-1]["end"],
            "text": "".join(x["word"] for x in current).strip(),
        })
    return cues


def load_audio_with_ffmpeg(path: Path):
    """Decode audio to 16 kHz mono float32 with ffmpeg, avoiding PyAV version issues."""
    import numpy as np
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
           "-f", "s16le", "-ac", "1", "-ar", "16000", "-"]
    raw = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Align narration subtitles with faster-whisper.")
    p.add_argument("audio", help="Path to the narration audio, e.g. voice/take.wav")
    p.add_argument("--out-dir", default=None, help="Output folder (default: folder of the audio file)")
    p.add_argument("--model", default="small", help="Whisper model size or path (default: small)")
    p.add_argument("--language", default="zh", help="Language code, e.g. zh or en (default: zh)")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"], help="Compute device")
    p.add_argument("--compute-type", default="default",
                   help="CTranslate2 compute type, e.g. int8, float16 (default: library default)")
    p.add_argument("--beam-size", type=int, default=5)
    p.add_argument("--no-vad", action="store_true", help="Disable voice activity detection filtering")
    p.add_argument("--initial-prompt", default=None,
                   help="Optional hint text, e.g. product names from the script, to help spelling")
    p.add_argument("--max-chars", type=int, default=0,
                   help="If > 0, split captions into cues of at most this many characters using word timestamps")
    p.add_argument("--json-name", default="timestamps.json")
    p.add_argument("--srt-name", default="subtitles.srt")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    audio = Path(args.audio)
    if not audio.is_file():
        print(f"error: audio file not found: {audio}", file=sys.stderr)
        return 2

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("error: faster-whisper is not installed. Run: pip install faster-whisper", file=sys.stderr)
        return 3

    out_dir = Path(args.out_dir) if args.out_dir else audio.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
    audio_input = load_audio_with_ffmpeg(audio) if shutil.which("ffmpeg") else str(audio)
    segments_iter, info = model.transcribe(
        audio_input,
        language=args.language or None,
        beam_size=args.beam_size,
        word_timestamps=True,
        vad_filter=not args.no_vad,
        initial_prompt=args.initial_prompt,
    )

    segments: list[dict] = []
    for i, seg in enumerate(segments_iter):
        words = []
        for w in seg.words or []:
            words.append({
                "word": w.word,
                "start": round(float(w.start), 3),
                "end": round(float(w.end), 3),
                "probability": round(float(w.probability), 4),
            })
        segments.append({
            "id": i,
            "start": round(float(seg.start), 3),
            "end": round(float(seg.end), 3),
            "text": seg.text.strip(),
            "words": words,
        })

    result = {
        "audio": audio.name,
        "engine": "faster-whisper",
        "model": args.model,
        "language": info.language,
        "language_probability": round(float(info.language_probability), 4),
        "duration": round(float(info.duration), 3),
        "segments": segments,
    }

    json_path = out_dir / args.json_name
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    cues: list[dict] = []
    for seg in segments:
        if args.max_chars > 0 and seg["words"]:
            cues.extend(split_words_into_cues(seg["words"], args.max_chars))
        else:
            cues.append({"start": seg["start"], "end": seg["end"], "text": seg["text"]})

    lines: list[str] = []
    n = 0
    for cue in cues:
        if not cue["text"]:
            continue
        n += 1
        lines.append(str(n))
        lines.append(f"{format_srt_time(cue['start'])} --> {format_srt_time(cue['end'])}")
        lines.append(cue["text"])
        lines.append("")
    srt_path = out_dir / args.srt_name
    srt_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"segments: {len(segments)}, cues: {n}, duration: {result['duration']} s")
    print(f"wrote {json_path}")
    print(f"wrote {srt_path}")
    print("Next: compare the transcript with the approved script and fix names, numbers and negations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
