#!/usr/bin/env bash
# Puts the skill where Claude Code, Codex, Gemini CLI and Cursor look for it, then downloads the models.
#   bash install.sh            install or update (English)
#   bash install.sh other      the same, with Urdu, Hindi, Arabic and other languages
#   bash install.sh --zip      only rebuild dist/clip-campaign.zip
set -euo pipefail
cd "$(dirname "$0")"; SRC=skills/clip-campaign
if [ "${1:-}" = "--zip" ]; then
  P=python3; command -v $P >/dev/null || P=python
  $P - <<'P'
import os, zipfile
os.makedirs("dist", exist_ok=True)
with zipfile.ZipFile("dist/clip-campaign.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for d, dirs, files in os.walk("skills/clip-campaign"):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(files): p = os.path.join(d, f); z.write(p, os.path.relpath(p, "skills"))
P
  echo "dist/clip-campaign.zip is up to date"; exit 0
fi
L="${1:-en}"; case "$L" in en|eu|other) ;; *) echo "Use: bash install.sh [en|eu|other]"; exit 1;; esac
for D in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
  mkdir -p "$D"
  if [ -L "$D/clip-campaign" ]; then echo "$D/clip-campaign is a link, left as it is"; continue; fi
  rm -rf "$D/clip-campaign"; cp -R "$SRC" "$D/clip-campaign"; echo "installed in $D"
done
bash "$SRC/scripts/setup.sh" "$L"
echo; echo "Done. Restart your AI tool, then send it your campaign brief."
