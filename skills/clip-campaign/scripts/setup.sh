#!/usr/bin/env bash
# One-time setup: speech model, face finder, python packages. usage: setup.sh [en|eu|other]
#   en = English   eu = other European languages   other = Urdu, Hindi, Arabic and everything else
# Everything goes into one folder, ~/.clipkit (change it with CLIPKIT_HOME). To remove it all, delete that folder.
set -euo pipefail
LANG_SET="${1:-en}"; K="${CLIPKIT_HOME:-$HOME/.clipkit}"; mkdir -p "$K/models"; cd "$K"
case "$LANG_SET" in en|eu|other) ;; *) echo "Use: setup.sh en | eu | other"; exit 1;; esac
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  echo "ffmpeg is missing. Install it, then run this again:"; echo "  Ubuntu/WSL: sudo apt install ffmpeg      Mac: brew install ffmpeg      Windows: winget install Gyan.FFmpeg"; exit 1; fi
for t in curl tar; do command -v $t >/dev/null || { echo "$t is missing. Install it first."; exit 1; }; done
PY=""; for p in python3 python; do command -v $p >/dev/null && $p -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null && { PY=$p; break; }; done
[ -n "$PY" ] || { echo "Python 3.9 or newer is missing. Install it first."; exit 1; }
NEED="sherpa-onnx onnxruntime opencv-python-headless pillow numpy"; have(){ "$1" -c 'import sherpa_onnx, onnxruntime, cv2, PIL, numpy' 2>/dev/null; }
if ! have $PY; then
  if [ "$(id -u 2>/dev/null || echo 1)" = 0 ] && [ -z "${CLIPKIT_OWN_ENV:-}" ]; then $PY -m pip install -q --root-user-action=ignore --break-system-packages $NEED 2>/dev/null || $PY -m pip install -q $NEED     # a throw-away cloud workspace
  else      # somebody's own computer: keep the tools in their own box, never touch the system python
    V="$K/venv"; VP="$V/bin/python"; [ -d "$V/Scripts" ] && VP="$V/Scripts/python.exe"
    if ! [ -x "$VP" ]; then $PY -m venv "$V" || { rm -rf "$V"; echo "Could not make a python environment. On Ubuntu run: sudo apt install python3-venv"; exit 1; }; [ -d "$V/Scripts" ] && VP="$V/Scripts/python.exe"; fi
    have "$VP" || { echo "installing the python tools"; "$VP" -m pip install -q $NEED; }; PY="$VP"
  fi
  have $PY || { echo "The python tools did not install. Scroll up for the reason."; exit 1; }
fi
if [ ! -f mtcnn_ort/onet.onnx ]; then
  T=$(mktemp -d); $PY -m pip download -q --no-deps --no-binary :all: --no-build-isolation -d "$T" mtcnn-onnxruntime==0.0.1 2>/dev/null || $PY -m pip download -q --no-deps -d "$T" mtcnn-onnxruntime==0.0.1
  tar xzf "$T"/*.tar.gz -C "$T"; rm -rf mtcnn_ort; cp -r "$T"/mtcnn-onnxruntime-0.0.1/mtcnn_ort .; rm -rf "$T"
  sed -i.bak '/^import imghdr/d' mtcnn_ort/mtcnn_ort.py; sed -i.bak 's/^from cv2 import cv2.*/import cv2/; s/^    print(f"Use onnx.*/    pass/' mtcnn_ort/onnx_runner.py; rm -f mtcnn_ort/*.bak
fi
B=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
file(){ [ -s "$1" ] || { echo "downloading $3"; curl -fsSL --retry 3 -o "$1.part" "$2" && mv "$1.part" "$1"; }; }
get(){ [ -d "models/$1" ] || { echo "downloading the speech model"; rm -rf models/.new; mkdir models/.new; curl -fsSL --retry 3 "$B/$1.tar.bz2" | tar xj -C models/.new; mv "models/.new/$1" models/; rm -rf models/.new; }; }     # half a download never counts
file models/silero_vad.onnx "$B/silero_vad.onnx" "the voice finder"
file models/face_match.onnx https://github.com/yakhyo/auraface-onnx/releases/download/weights/auraface_r100.onnx "the face matcher (260 MB)"
case "$LANG_SET" in
  en) get sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8;;
  eu) get sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8;;
  *)  get sherpa-onnx-whisper-turbo;;
esac
echo "READY ($LANG_SET) in $K"
