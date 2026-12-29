---
name: clip-campaign
description: Turns a clipping campaign (brief, rules, long video) into finished vertical clips for YouTube Shorts, TikTok and Reels. Use whenever the user sends a clipping campaign, a brief, a footage link or a long video and wants clips, shorts, viral moments, hooks, captions or more reach. Asks a few questions, picks the best moments by video type, recommends how many clips, makes clip 1 for approval, then makes the rest in the same pattern and prepares the posting text.
---

# Clip campaign

The user earns from views on approved clips. Two things decide the money: the clip follows the brief (or it pays nothing), and the first seconds hold people (or nobody sees it). Every step serves one of those two.

Keep replies short and in simple English. Ask with a multiple-choice question tool when there is one (AskUserQuestion in Claude), otherwise in plain text. Do not ask for anything the brief already says.

This skill needs a tool that can run commands and has ffmpeg and python. Without that, do steps 1, 3 (from a transcript the user pastes), 4 and 7, write the cut list, and say plainly that the video itself can't be made there.

## The flow

1. Read the brief and ask what is missing
2. Get the footage
3. Scan the whole video and score the moments
4. Agree on the moments and the number of clips
5. Make clip 1, check it, get approval
6. Lock the pattern and make the rest
7. Hand over the clips with the posting text
8. Learn from the results

Keep one file, `campaign.json`, in the working folder with the rules, the approved pattern and the clip list. It is the memory for the whole campaign.

## 1. Brief and questions

Turn the brief into a checklist: allowed platforms, length, required logo / tag / hashtag / ad label, banned things, audience, minimum views, payout and cap, deadline, submission rule. If there is a rules or terms link, read it. Read `references/platforms.md` for the platform rules and the usual reasons clips get rejected.

**Know whose campaign it is before choosing a single moment.** Someone is paying for these clips, and the clips have to help them. Briefs often don't say who. Work it out from the footage, the channels linked and the names, then confirm it with the user in one question: "Who is running this, and is there anyone we must not promote?" Write the answer in `campaign.json` as `client`, `rivals` and `goal`.

When two people or brands appear together (a fight, a debate, a comparison), the other side is in the clip only as the opponent. For the client:
- They get the strong line, the last word and the best picture. Their name comes first in titles, tags and thumbnails
- No clip, title, thumbnail or pinned comment makes them look weak, foolish or beaten, even when it's the funniest or most clickable moment
- No clip promotes a rival: no praise, predictions of the rival winning, or rival products
- Critics, commentators and reaction videos count too. Read what they actually say before using them
- Stay honest while doing it: choose favourable moments, never cut words so someone seems to say what they didn't

Then ask only for the gaps, at most 4 questions in one go, for example:

| Question | Options to offer |
|---|---|
| Who is running the campaign, so who is the main person? | The people or brands seen in the footage / Not sure |
| Where will you post? | YouTube Shorts / TikTok / Instagram Reels / more than one |
| Which caption style? | Pop (word jumps and lights up) / Box (colour box follows the voice) / Slam (big words) / Copy a clip I'll send |
| Does the brief require anything on the clip? | Nothing / Logo or watermark / Tag or hashtag / Ad label |
| Who watches your account? | Mostly the campaign's audience / Mixed / New account / Not sure |

If the user doesn't know an answer, choose the safe default, say which one, and carry on.

Warn early about anything that can cost the payout: wrong audience, a language mismatch, a closed or nearly spent budget, a footage owner likely to claim copyright. Check that the campaign is still open before heavy work.

## 2. Footage

Use only footage the campaign provides or clearly allows. That is a normal brief rule and it protects the user's channel.

- **Attached or in a connected folder:** use it. Files copied from the user's computer are limited to 400 MB each.
- **A link (Frame.io, Drive, YouTube, Dropbox):** look at it in the browser for size and length. The user types any passphrase themselves. Ask before downloading, with file name, size and source. The workspace shell usually cannot reach these sites, so the file normally goes to the user's computer.
- **Bigger than 400 MB:** don't move the whole video. The user runs two small commands.

First, only the sound (about 30 MB per hour):

```bash
ffmpeg -i "VIDEO" -vn -ac 1 -b:a 64k audio.m4a
```

Then, once the moments are chosen, only those parts in full quality. Write the command for them with real times, 3 seconds early and 3 seconds late, one line per moment:

```bash
ffmpeg -ss 00:12:07 -i "VIDEO" -t 58 -c copy -avoid_negative_ts make_zero part_01.mp4
```

Times inside each part start again from zero, so run `transcribe.py` again on every part before editing.

## 3. Scan and score

`S` is this skill's `scripts` folder. Set up once per session (about a minute):

```bash
bash $S/setup.sh en        # en = English, eu = other European languages, other = Urdu, Hindi, Arabic and the rest
python3 $S/transcribe.py audio.m4a words.json --lang en
python3 $S/moments.py audio.m4a words.json moments.md
```

When people are on screen, also find out who is where. `cast` makes a numbered picture sheet of everyone seen. Look at it, match the main person to a letter (one person can have two rows, for example front and side), and ask the user if unsure. `find` lists every moment that person's face can be seen, and how large it is:

```bash
python3 $S/faces.py cast video.mp4 --out cast --every 2
python3 $S/faces.py find video.mp4 --cast cast.json --id H J --start 185 --end 315
```

In a crowded scene these run at about real time, so for long videos check only the parts around your candidates.

English takes about 7 minutes per hour of video on two cores. "other" runs at about real time, so run long files in the background or in pieces, and say that word times inside a phrase are estimated.

Read all of `moments.md`, not only the top of it. Reactions mark where the crowd or the energy peaked; the moment is what came before. Work out the video type, then read its row in `references/video-types.md`: it says what to look for, how long, how many, and which cut settings fit.

**The main person carries the clip.** Before scoring a candidate, compare its times with the `find` list. If the moment is mostly someone else, or the main person is only heard, it needs pictures of the main person from elsewhere in the same scene, or it is not a candidate.

If the picture matters (sports, streams, reactions, anything shown rather than said), also pull a few stills around each candidate before scoring it.

Score each candidate 0-5 on:

1. **Hook:** would a stranger stop in the first 2 seconds?
2. **Stands alone:** makes sense with no context from the full video
3. **Payoff:** a clear laugh, twist, answer or reaction
4. **Feeling:** makes people laugh, argue, relate, or send it to a friend
5. **Fit:** helps the client, matches the brief and the audience, no banned content. A moment that hurts the client or promotes a rival scores 0

Keep 18 and above. Drop anything with a 0 or 1 in Hook or Fit whatever the total, because those two decide reach and approval.

## 4. Agree on moments and count

Show a short ranked table: time, what happens, why it works, length after cutting, score, and 2 title options. Then recommend a number with the reason. Quality sets the number, not the video length: the row in `video-types.md` is a ceiling. Suggest a first batch of 3-5, then more in the style that performs, because results from real viewers beat any prediction.

If the user has clips from a friend or knows which moments are already posted, avoid those moments. Near copies lose reach and can be rejected.

Ask: which moment for clip 1 (recommend one), and how many in total.

## 5. Clip 1

Read `references/style.md` before the first edit. It has the cutting method, the title method and every spec field.

Put the main person in `pattern` as `person`, and mark the pieces where he or she is the one talking with `"who": "main"`. Then the camera follows that face, and the checker measures it.

Build the edit as a list of kept pieces, not one long section. Reorder only to put the strongest line first as a teaser. Never cut so that a person seems to say something they didn't mean: it misleads viewers and gets campaigns pulled.

```bash
python3 $S/render.py campaign.json out --only 01_name
python3 $S/check.py out --spec campaign.json --max 60 --lang en
```

`check.py` prints PROBLEM lines (`!`) that must be fixed and tips (`-`) to look into. It reports how long the main person is seen, whether that starts in the first 2 seconds, and words that may have been cut in half. Listen to each one it names. If the main person falls short, change the pieces: other shots of the same scene, a second camera (`cams`), or a different moment. Don't lower the limit to make a clip pass. It can be waived only when the user agrees, for example for a reaction clip about someone else.

Look at the contact sheet yourself, then fix and render again if any of these is wrong:

- The first frame is clear and the title is readable at once
- The main person is the one you see, from the first 2 seconds to the last shot
- The framing is medium: head, shoulders and chest. A close shot appears once or twice, on the strongest line
- No caption covers the eyes or mouth
- Caption words are right, above all names, brands and numbers (correct with `fix`)
- Something changes every 2-3 seconds, for a reason (a new speaker, a reaction, a stronger line), not like a metronome
- It ends right after the payoff, with no dead air
- The client comes out of it looking good, and no rival is promoted
- Every line of the brief's checklist is met, with no logo that isn't required

Send the clip with one line on what to look at, then ask: Approve / Change the title / Change the captions / Cut tighter / Try another moment.

## 6. Lock the pattern, make the rest

When clip 1 is approved, copy its settings into `pattern` in `campaign.json` and list the other clips under `clips`. Everything in `pattern` applies to all of them, so the set looks like one channel.

Keep the same inside one campaign: layout, captions, title style, sound. **Start each new campaign with a different caption style and colour from the last one**, and write the choice in `campaign.json`. Viewers and reviewers who see the same look everywhere take it for a template. Change every time: the moment, the opening, the title wording, the piece order, the zooms. Platforms reduce the reach of template copies, so each clip needs its own idea, not just its own timestamps.

Logos burned into footage: give each file its logo-free area with `safe`, and the framing stays inside it. Check every sheet for them, including thumbnails.

If the user posts on several accounts or platforms, check the campaign's limit on accounts per platform first, then make a separate version for each (a different title, opening and cut), never the same file twice. Render, run `check.py`, look at every sheet, and send in batches of up to 5.

## 7. Posting text

With each clip give: file, platform title (under 60 characters, not the same words as the on-screen title), description with required tags, up to 3 hashtags, and the ad disclosure step for that platform. Then the order to post in, strongest first, and the submission deadline.

The user posts and submits. Never suggest bought views, engagement groups, or ways to hide an account's real location: they lead to bans and lost payouts.

## 8. Learn

When the user reports results, compare the winners with the rest: moment type, first line, title wording, length. Say what to repeat and what to drop, update `pattern`, and use it for the next batch. If a lesson holds over several campaigns, offer to update this skill.

If editing needs something these scripts don't do, OpusClip has a Claude connector on its paid plan. Offer it only for large volumes, and only if the campaign allows sending its footage to another service.
