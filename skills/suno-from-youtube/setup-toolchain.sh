#!/usr/bin/env bash
# Build the Python audio-analysis toolchain used by suno-from-youtube.
# Verified working on macOS arm64, 2026-12-03.
#
# WHY THIS SCRIPT EXISTS: madmom does not build anywhere without three patches
# (see below), and every "madmom install fails" report in earlier sessions was
# these same three issues. Run this once; it is idempotent.
#
# Usage:  bash setup-toolchain.sh
#         SUNO_TOOLS="$HOME/.dsh/skills/suno-from-youtube/.toolchain" bash setup-toolchain.sh
#
# All uv dirs are redirected into the tools dir because the default
# ~/.cache/uv and ~/.local/share/uv paths are NOT writable under the DSH
# file sandbox ("Operation not permitted (os error 1)").

set -euo pipefail

TOOLS="${SUNO_TOOLS:-/tmp/suno-tools}"
export UV_CACHE_DIR="$TOOLS/uvcache"
export UV_TOOL_DIR="$TOOLS/uvtools"
export UV_PYTHON_INSTALL_DIR="$TOOLS/uvpython"
mkdir -p "$TOOLS"

command -v uv >/dev/null || { echo "FATAL: uv not found. Install: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }
echo "uv $(uv --version)"

# ---------------------------------------------------------------- madmom venv
# madmom 0.16.1 (2018) needs Python <=3.10 and three source patches:
#   1. build isolation OFF, with Cython/numpy/setuptools pre-installed
#   2. `from collections import MutableSequence` -> collections.abc  (Py3.10+)
#   3. `np.float` -> `np.float64` across ~18 files              (numpy >=1.24)
# Without patch 3 the chord/label CRF pipeline crashes at RUNTIME, not at build
# time -- which is why madmom looks installed and then fails on first use.
MMV="$TOOLS/madmom-venv"
if [ -x "$MMV/bin/python" ] && "$MMV/bin/python" -c "import madmom" >/dev/null 2>&1; then
  echo "madmom venv already OK at $MMV"
else
  echo "building madmom venv (python 3.10)..."
  uv venv --python 3.10 "$MMV"
  uv pip install --python "$MMV/bin/python" "numpy==1.23.5" "scipy<1.14" "Cython<3" "setuptools<81" wheel
  uv pip install --python "$MMV/bin/python" --no-build-isolation madmom
  SP="$MMV/lib/python3.10/site-packages/madmom"
  sed -i '' 's/^from collections import MutableSequence/from collections.abc import MutableSequence/' "$SP/processors.py"
  "$MMV/bin/python" - "$SP" <<'PY'
import re, sys, pathlib
root = pathlib.Path(sys.argv[1]); n = 0
for p in root.rglob("*.py"):
    s = p.read_text()
    s2 = re.sub(r"np\.float\b(?!64|32|16)", "np.float64", s)
    if s2 != s:
        p.write_text(s2); n += 1
print("patched np.float in", n, "files")
PY
  "$MMV/bin/python" -c "import madmom; from madmom.features.chords import DeepChromaChordRecognitionProcessor; print('madmom', madmom.__version__, 'OK')"
fi

# -------------------------------------------------------------- demucs venv
# Do NOT use the `demucs` CLI: torchaudio.save lost its encoder (now requires
# TorchCodec), so stems must be written with soundfile instead. analyze.py
# calls demucs.api directly for that reason.
DU="$TOOLS/demucs-venv"
if [ -x "$DU/bin/python" ] && "$DU/bin/python" -c "import demucs.api" >/dev/null 2>&1; then
  echo "demucs venv already OK at $DU"
else
  echo "building demucs venv..."
  uv venv --python 3.12 "$DU"
  uv pip install --python "$DU/bin/python" torch torchaudio demucs numpy soundfile librosa
  "$DU/bin/python" -c "import demucs.api, torch; print('demucs OK torch', torch.__version__)"
fi

# ----------------------------------------------------------- basic-pitch venv
# basic-pitch needs an ONNX backend (no TF wheels for arm64 mac).
# setuptools<81 is required because its resampy dep still imports pkg_resources.
BP="$TOOLS/basicpitch-venv"
if [ -x "$BP/bin/python" ] && "$BP/bin/python" -c "from basic_pitch.inference import predict" >/dev/null 2>&1; then
  echo "basic-pitch venv already OK at $BP"
else
  echo "building basic-pitch venv (python 3.11, onnx)..."
  uv venv --python 3.11 "$BP"
  uv pip install --python "$BP/bin/python" "basic-pitch[onnx]" "setuptools<81" "scikit-learn<1.6" numpy soundfile
  "$BP/bin/python" -c "from basic_pitch.inference import predict; print('basic-pitch ONNX OK')"
fi

echo
echo "Toolchain ready at $TOOLS"
echo "  madmom:      $MMV/bin/python   chords, key, beats, tempo"
echo "  demucs:      $DU/bin/python    stems: drums/bass/other/vocals"
echo "  basic-pitch: $BP/bin/python    audio -> MIDI notes"
echo "Export SUNO_TOOLS=$TOOLS so analyze.py can find them."
echo
echo "Disk: the uv package cache ($TOOLS/uvcache) is ~1.5G of the ~3.3G total."
echo "It is safe to delete once all three venvs are built: rm -rf $TOOLS/uvcache"
