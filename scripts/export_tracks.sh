#!/usr/bin/env bash
# Export the delivery tracks for a tutorial video.
#
# Usage:
#   export_tracks.sh <rendered_video> <narration_audio> [out_dir]
#
#   rendered_video   Video rendered by Remotion. Any audio in it is ignored.
#   narration_audio  The voiceover file (WAV or any format ffmpeg can read).
#   out_dir          Output folder (default: out)
#
# Produces:
#   out_dir/Final.mp4  rendered video with the narration (H.264 + AAC)
#   out_dir/Video.mp4  rendered video with no audio stream
#   out_dir/Voice.wav  narration as 48 kHz PCM WAV
#
# Environment:
#   AUDIO_BITRATE  AAC bitrate for Final.mp4 (default: 192k)
#   FORCE=1        overwrite existing output files

set -euo pipefail

usage() {
  sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ $# -lt 2 || $# -gt 3 || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 1
fi

VIDEO="$1"
AUDIO="$2"
OUT_DIR="${3:-out}"
AUDIO_BITRATE="${AUDIO_BITRATE:-192k}"

for tool in ffmpeg ffprobe; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "error: $tool not found in PATH" >&2
    exit 2
  fi
done

[[ -f "$VIDEO" ]] || { echo "error: rendered video not found: $VIDEO" >&2; exit 2; }
[[ -f "$AUDIO" ]] || { echo "error: narration audio not found: $AUDIO" >&2; exit 2; }

has_stream() {
  # $1 = file, $2 = stream selector (v:0 or a:0)
  [[ -n "$(ffprobe -v error -select_streams "$2" -show_entries stream=index -of csv=p=0 "$1")" ]]
}

duration() {
  ffprobe -v error -show_entries format=duration -of csv=p=0 "$1"
}

has_stream "$VIDEO" v:0 || { echo "error: no video stream in $VIDEO" >&2; exit 2; }
has_stream "$AUDIO" a:0 || { echo "error: no audio stream in $AUDIO" >&2; exit 2; }

mkdir -p "$OUT_DIR"
FINAL="$OUT_DIR/Final.mp4"
SILENT="$OUT_DIR/Video.mp4"
VOICE="$OUT_DIR/Voice.wav"

if [[ "${FORCE:-0}" != "1" ]]; then
  for f in "$FINAL" "$SILENT" "$VOICE"; do
    if [[ -e "$f" ]]; then
      echo "error: $f already exists. Set FORCE=1 to overwrite." >&2
      exit 3
    fi
  done
fi

VIDEO_DUR="$(duration "$VIDEO")"
AUDIO_DUR="$(duration "$AUDIO")"
echo "video duration: ${VIDEO_DUR}s, narration duration: ${AUDIO_DUR}s"
awk -v v="$VIDEO_DUR" -v a="$AUDIO_DUR" 'BEGIN { d = v - a; if (d < 0) d = -d; exit !(d > 0.5) }' \
  && echo "warning: video and narration durations differ by more than 0.5 s" >&2 || true

# 1. Narration track: 48 kHz PCM WAV, starting at 00:00.
ffmpeg -hide_banner -loglevel error -y -i "$AUDIO" \
  -map 0:a:0 -vn -ar 48000 -c:a pcm_s16le "$VOICE"

# 2. Silent video: copy the video stream, drop every audio stream.
ffmpeg -hide_banner -loglevel error -y -i "$VIDEO" \
  -map 0:v:0 -c:v copy -an -t "$AUDIO_DUR" -movflags +faststart "$SILENT"

# 3. Final: rendered picture plus narration, trimmed to the narration length.
ffmpeg -hide_banner -loglevel error -y -i "$VIDEO" -i "$VOICE" \
  -map 0:v:0 -map 1:a:0 \
  -c:v copy -c:a aac -b:a "$AUDIO_BITRATE" -ar 48000 \
  -t "$AUDIO_DUR" -movflags +faststart "$FINAL"

# Checks.
fail=0
for f in "$FINAL" "$SILENT" "$VOICE"; do
  [[ -s "$f" ]] || { echo "check failed: missing or empty $f" >&2; fail=1; }
done

has_stream "$FINAL" v:0 || { echo "check failed: Final.mp4 has no video stream" >&2; fail=1; }
has_stream "$FINAL" a:0 || { echo "check failed: Final.mp4 has no audio stream" >&2; fail=1; }
if has_stream "$SILENT" a:0; then
  echo "check failed: Video.mp4 still has an audio stream" >&2
  fail=1
fi

if ! ffmpeg -v error -i "$FINAL" -f null - 2>/dev/null; then
  echo "check failed: Final.mp4 does not decode cleanly" >&2
  fail=1
fi

FINAL_DUR="$(duration "$FINAL")"
awk -v f="$FINAL_DUR" -v a="$AUDIO_DUR" 'BEGIN { d = f - a; if (d < 0) d = -d; exit !(d > 0.2) }' \
  && { echo "warning: Final.mp4 duration (${FINAL_DUR}s) differs from narration (${AUDIO_DUR}s)" >&2; } || true

if [[ $fail -ne 0 ]]; then
  exit 4
fi

echo "wrote $FINAL  (${FINAL_DUR}s)"
echo "wrote $SILENT"
echo "wrote $VOICE"
echo "checks passed. Still look at 5 frames and the last frame for text problems."
