# For AI tools opening this repository

This repository holds one skill. When the user sends a clipping campaign, a brief, or a long video to turn into short clips, read `skills/clip-campaign/SKILL.md` and follow it.

- Run `bash skills/clip-campaign/scripts/setup.sh en` once before the first clip (`other` for Urdu, Hindi, Arabic)
- After changing any script, run `python3 skills/clip-campaign/tests/selftest.py`. All tests must pass
- After changing anything in `skills/clip-campaign`, run `bash install.sh --zip` to refresh `dist/clip-campaign.zip`
- Never commit videos, campaign footage, briefs, links with passwords, or cast files with people's faces
