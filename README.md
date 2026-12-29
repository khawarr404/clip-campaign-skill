<p align="center"><img src="docs/images/banner.png" alt="Clip Campaign: one long video in, short clips ready to post out" width="100%"></p>

<p align="center">
  <a href="#setup"><b>Setup</b></a> &nbsp;·&nbsp;
  <a href="#your-first-clip"><b>Your first clip</b></a> &nbsp;·&nbsp;
  <a href="#caption-styles"><b>Caption styles</b></a> &nbsp;·&nbsp;
  <a href="#rules-it-follows"><b>Rules it follows</b></a> &nbsp;·&nbsp;
  <a href="#when-something-goes-wrong"><b>Help</b></a>
</p>

Give your AI a clipping campaign and the long video. It reads the rules, finds the best moments, cuts them into vertical clips with moving captions, checks them, and writes the titles and tags. You approve the first clip before it makes the rest.

<img src="docs/images/steps.png" alt="Six steps: send the brief, it scans the video, you choose, clip 1, the rest, post" width="100%">

## Setup

You need **[ffmpeg](https://ffmpeg.org/download.html)**, **Python 3.9 or newer**, and about **1.5 GB** of free space. On Windows, use [WSL](https://learn.microsoft.com/windows/wsl/install) or Git Bash.

Choose your AI tool:

<details open>
<summary><b>Claude (app or website)</b>: the easiest, nothing to install on your computer</summary>

<br>

1. Download [`dist/clip-campaign.zip`](dist/clip-campaign.zip). Don't unzip it.
2. In Claude, open **Settings → Capabilities** and turn on **Code execution and file creation**.
3. Open **Plugins → Add → Upload plugin** and choose the zip. If you see **Customize** instead, use **Customize → Skills → + → Create skill → Upload a skill**.
4. Start a new chat and send your campaign brief.

</details>

<details>
<summary><b>Claude Code, ChatGPT Codex, Gemini CLI, Cursor</b>: one command for all of them</summary>

<br>

```bash
git clone git@github.com:khawarr404/clip-campaign-skill.git
cd clip-campaign-skill
bash install.sh
```

This copies the skill to the two places these tools read, then downloads the speech and face models.

| Tool | Reads the skill from | Start it with |
|---|---|---|
| Claude Code | `~/.claude/skills` | `/clip-campaign` |
| Codex (command line, editor, ChatGPT desktop app) | `~/.agents/skills` | `$clip-campaign`, or `@` in the desktop app |
| Gemini CLI | `~/.agents/skills` | just ask. Check with `/skills list` |
| Cursor | `~/.agents/skills` | `/clip-campaign` |

Restart the tool if the skill doesn't show up.

</details>

<details>
<summary><b>ChatGPT (website)</b>: planning, and editing only if your workspace allows downloads</summary>

<br>

Uploading skills is offered on Business, Enterprise, Healthcare and Edu plans: **Plugins → Skills → Add → Upload from your computer**, then choose `dist/clip-campaign.zip`.

The website may not be allowed to download the models. It can still read the brief, choose moments from a transcript and write titles. To make the video itself, use Codex.

</details>

<details>
<summary><b>Any other AI tool</b></summary>

<br>

If the tool can run commands on your computer, open this folder in it and say:

> Read `skills/clip-campaign/SKILL.md` and follow it for this campaign.

If it can only chat, attach `SKILL.md` and the files in `references`. It can plan the clips, but it can't make the video.

</details>

**Check that it works** (about a minute, no video needed):

```bash
python3 skills/clip-campaign/tests/selftest.py
```

You should see `10 passed, 0 failed`.

## Your first clip

Copy this, fill in the gaps, and send it with your video:

```text
Use the clip-campaign skill.

Campaign brief: [paste everything, including the banned list]
Who is paying: [name]
Main person to show: [name]
Video: [attach it, or say which folder it is in]
I post on: [YouTube Shorts / TikTok / Reels]
```

It asks a few short questions, shows you a ranked list of moments, and makes **clip 1**. Then you can simply say:

| You want | Say |
|---|---|
| A different opening | "Start with the line where he shouts" |
| Another look | "Use the box captions in red" |
| A faster clip | "Cut it to 20 seconds" |
| The rest of them | "Clip 1 is good, make the next four" |
| Posting text | "Give me titles, descriptions and tags for all" |

## Caption styles

<img src="docs/images/captions.gif" alt="Six moving caption styles: pop, box, bounce, fill, slam and clean" width="100%">

Every word appears when it is spoken. English, other European languages, Urdu, Arabic and Hindi work, and right-to-left text is handled for you. Use a different style for each campaign, so your channel doesn't look like a template.

## Rules it follows

<img src="docs/images/shots.png" alt="Wide, medium and close framing, with medium as the default" width="100%">

<br>

<img src="docs/images/focus.png" alt="Measured result: the main person is seen for 15 percent of a bad clip and 73 percent of a good one" width="100%">

Each finished clip is measured before you see it:

- **Main person:** on screen in the first 2 seconds, and for at least 70% of the clip
- **Cuts:** moved to the quiet spot between two words. Then it listens again for words that got cut
- **The one who pays:** never made to look weak, and no rival is promoted
- **Logos:** burned-in channel logos stay out of the frame
- **Basics:** size, length, loudness and black screens

It won't buy views, use engagement groups, hide where an account is, or cut a sentence so someone seems to say what they didn't.

## When something goes wrong

| You see | Do this |
|---|---|
| `ffmpeg is missing` | Ubuntu: `sudo apt install ffmpeg`. Mac: `brew install ffmpeg`. Windows: `winget install Gyan.FFmpeg` |
| `The tools are not installed yet` | `bash skills/clip-campaign/scripts/setup.sh en` |
| Wrong words in Urdu or Hindi | Run `setup.sh other` once, and tell your AI which language is spoken |
| A name is spelled wrong | Tell your AI the right spelling. It fixes every caption |
| The clip follows the wrong person | Say "show me who is in the video", then pick the letter |
| It takes long | Normal without a graphics card. Finding people in a crowd runs at about the speed of the video |

To update: `git pull`, then `bash install.sh` again. To remove it: delete `~/.clipkit` and the `clip-campaign` folders in `~/.claude/skills` and `~/.agents/skills`.

## What's inside

```text
skills/clip-campaign/
├── SKILL.md          the steps the AI follows
├── references/       cutting style, video types, platform rules
├── scripts/          speech to text, moment finder, face finder, editor, checker
├── tests/            the self-test
└── assets/fonts/     caption fonts
dist/clip-campaign.zip   the same skill, ready to upload
install.sh               puts it in the right folders
```

**Privacy:** everything runs on the machine where your AI runs its commands. The face finder only compares faces inside your own footage. It doesn't know who anyone is and looks nobody up.

**Credits:** speech by [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) with NVIDIA Parakeet and OpenAI Whisper, faces by [AuraFace](https://huggingface.co/fal/AuraFace-v1) (Apache 2.0) and MTCNN. Fonts are TikTok Sans, Montserrat, Anton and Noto Sans, all under the Open Font License in `assets/fonts`.

This repository is private. Please ask the owner before sharing it.
