"""Shared start-up: finds the kit folder and, if the tools live in its own python environment, switches to it."""
import os, sys, importlib.util
K = os.environ.get("CLIPKIT_HOME") or os.path.expanduser("~/.clipkit")
_v = next((p for p in (K + "/venv/bin/python", K + "/venv/Scripts/python.exe") if os.path.exists(p)), None)
if _v and not os.environ.get("CLIPKIT_VENV") and any(importlib.util.find_spec(m) is None for m in ("cv2", "sherpa_onnx", "PIL", "onnxruntime", "numpy")):
    import subprocess; sys.exit(subprocess.call([_v] + sys.argv, env={**os.environ, "CLIPKIT_VENV": "1"}))
if any(importlib.util.find_spec(m) is None for m in ("numpy", "cv2", "PIL")): sys.exit("The tools are not installed yet. Run: bash scripts/setup.sh en")
sys.path.insert(0, K)
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")
