# Style and render settings

Contents: the cutting method, looking hand-made, titles, captions, sound, spec fields, example.

## The cutting method

Learned from an editor whose clips get good views. In the recording studied he took a 3.5 minute part of a stand-up show down to 28 seconds in about 15 pieces.

1. **Take the whole bit first**, then delete. Keep only setup, turn, payoff and reaction.
2. **Delete anything the ending doesn't need:** repeats, "you know", side stories, walking, long laughs.
3. **Open on the strongest line.** Viewers decide in about 2 seconds. Options: start mid-sentence at the interesting word, start with the reaction, or show 1-2 seconds of the payoff and then go back. Never open on a greeting, a logo or silence.
4. **Change something every 2-3 seconds:** a cut, another speaker, a reaction, a crowd shot.
5. **Stay on the main person.** See them in the first 2 seconds and for at least 70% of the clip. When they talk, show their face.
6. **Hide cuts with sound.** Let the laugh or room sound run on under the next piece.
7. **Stop on the payoff.** One short reaction, then end. If the last line leads back into the first, viewers watch again.

Skip stacked "4K", "8K" or "clear" filters. They make skin look fake.

## Looking hand-made

From an experienced clipper's review of our first clips: they looked like a tool had made them. What fixed it:

- **Medium shots.** Head, shoulders and chest, as in an interview. Filling the screen with a face in every piece is the most common sign of automatic editing. `shot: "medium"` is the default; save `close` for the one line that matters most
- **Captions that move with the voice**, in the style of the popular CapCut and Premiere looks. A still yellow word in the same spot looks like a template
- **Cuts between words, never through them.** Cuts move by themselves to the quietest spot nearby. If the checker still names a word, listen and move the cut by hand
- **Uneven rhythm.** Hold a strong look for 3-4 seconds, then cut twice in one second. Equal pieces feel mechanical

## Titles

The title does half the work. It stays on screen, so it must make sense with the sound off.

Write one that describes the clip, then rewrite it so the viewer needs to know what happened:

- Describes: "Texas Has Some VERY Specific Neighbors"
- Makes you watch: "Bro Somehow Found a Way to Get Offended Twice 😭"

Rules:
- 5-10 words, two lines at most, words people really say
- Name the topic or person when the brief wants text about the clip. "Texans Got Offended Twice in One Joke 😭" keeps the curiosity and stays relevant
- Never generic ("I can't believe this happened"). Campaigns reject it as adding no value
- Never promise something the clip doesn't show
- One emoji at most, at the end
- Put the client's name first, and never make them the joke. Client KSI: "KSI Had to Be Held Back From Jake Paul" works. "The Commentators Had No Mercy on KSI" does not, however many clicks it might get

Shapes that work: a person + a strange action / a rule being broken / the exact number or price / the question everyone would ask / the reply nobody expected.

Give 2-3 options that differ in idea, not only in wording.

## Captions

| Style | Looks like | Good for |
|---|---|---|
| `pop` (default) | up to 3 white words, the spoken one jumps and turns yellow | podcasts, sports, reactions |
| `box` | a coloured box slides from word to word | interviews, business, streams |
| `bounce` | words land one after another | comedy, stories |
| `fill` | colour runs through each word as it is said | music, motivation |
| `slam` | one or two very large words drop in | hype, fights, trailers |
| `clean` | small, soft fade | film, education, premium brands |
| `oneword` | one tilted yellow word at a time | fast comedy. Overused, so not two campaigns in a row |

- `caption_color` changes the highlight colour. Take it from the campaign's own colours when it has them
- `emphasis` colours and enlarges the 1-3 words that carry the clip, such as a name or a number
- Urdu, Arabic and Hindi switch to a matching font and reading direction by themselves
- Keep captions near the middle, below the face. The bottom and the right edge are covered by the app's buttons
- Captions must match what is said. Use `fix` for names, `bleep` to mute and star out swear words when the brief or platform needs it

## Sound

Loudness is set automatically. Add no music unless the brief allows it: a song can bring a copyright claim. The user can add a trending sound in the app at very low volume.

## Spec fields

`campaign.json` holds `pattern` (shared) and `clips` (each clip). A clip can override any shared field.

| Field | Meaning |
|---|---|
| `src`, `words` | video file, and its words.json |
| `preset` | `title-bar` (black bar with the title on top, thin bar below) or `full` (full screen, title in white boxes for 3 s) |
| `caption` | `pop`, `box`, `bounce`, `fill`, `slam`, `clean`, `oneword`, `none` |
| `caption_color`, `emphasis` | highlight colour as `"#FFE100"`, and a list of key words |
| `person` | the main person: `{"name": "KSI", "cast": "cast.json", "id": ["H", "J"]}`. Auto framing follows this face |
| `shot` | `medium` (default), `wide` or `close`: brings the face to that size |
| `snap` | how far a cut may move to a quiet spot, default 0.28 s. `0` turns it off |
| `safe` | the part of a file without a burned-in logo: `{"dazn.mp4": [0, 0, 0.89, 1]}` = left, top, right, bottom from 0 to 1. The framing never leaves it |
| `push` | slow zoom inside each piece, for example `1.05` |
| `title` | on-screen title, emoji allowed. `\|` sets the line break by hand |
| `segments` | kept pieces in play order: `[start, end]` or an object, see below |
| `gap` | cut any pause longer than this many seconds. `null` keeps every pause |
| `pre`, `post` | seconds kept before and after speech at each cut. Raise `post` to keep laughs |
| `laugh_tail` | seconds the old sound runs on under the next piece |
| `zoom` | exact zooms used in turn per piece, instead of `shot` |
| `fix` | one wrong word to the right text: `{"gabrial": "Gabriel"}` |
| `bleep` | words to mute and star out |
| `caption_y`, `caption_size` | move or resize captions (screen is 1080 x 1920) |
| `title_secs`, `title_y` | `full` preset only |
| `bars` | `[top, bottom]` black bar height in pixels |
| `logo`, `logo_pos`, `logo_w` | only when the brief requires a logo. `tl`, `tr`, `bl` |
| `cams` | extra cameras of the same event: `{"close": {"src": "b.mp4", "offset": -207.45}}`. Offset = time in that file minus time in `src`. Find it by matching the same spoken word in both transcripts |
| `fit_zoom` | how large wide content sits in `fit`, default 1.25 |

A segment object can hold `s`, `e` and:
- `x`: 0 is left, 1 is right. Follow the face nearest this side. Use it to choose the speaker
- `shot`: `wide`, `medium` or `close` for this piece. `zoom`: an exact zoom instead, 1.0-1.6. Above that the picture gets soft
- `who`: `"main"` when the main person is talking in this piece. The checker then expects to see the face
- `layout`: `fit` (whole picture on a soft background) or `split`
- `split`: `{"top": [x, y, w, h], "bottom": [x, y, w, h], "share": 0.4}` as parts of the picture from 0 to 1, for a face cam over a game. It can also sit in `pattern`
- `cam`: take only the picture from this camera in `cams`, and keep the sound and captions from `src`. A camera that points at `src` itself with another offset shows a different shot from the same file under a voice
- `src`, `words`: take picture, sound and captions from another file for this piece
- `cx`, `cy`, `cx2`: fixed framing by hand, 0 to 1, for the centre of the frame. `cx2` pans slowly. Use it when two faces share the shot, or to keep a logo out of frame
- `caps: false`: no captions on this piece. `gain`: louder or quieter, 1 is unchanged. `laugh_tail`: its own value
- `gap`: its own pause setting. `hold: true` keeps the end of the piece as given

With automatic framing the camera stays still when the speaker is still and pans gently when they move. Pieces with no face use `fit`.

## Example

```json
{
  "rules": {"platforms": ["youtube"], "max_seconds": 60, "logo": "none", "text": "must be about the clip"},
  "pattern": {"src": "part_01.mp4", "words": "part_01.json", "preset": "title-bar", "caption": "bounce", "gap": 0.8, "post": 0.5, "laugh_tail": 0.6,
              "person": {"name": "Gabriel", "cast": "cast.json", "id": "A"}},
  "clips": [
    {"id": "01_offended_twice", "title": "Texans Got Offended Twice in One Joke 😭",
     "segments": [[41.2, 43.0], [3.1, 9.8], {"s": 14.0, "e": 21.5, "shot": "close", "who": "main"}, [36.0, 45.5]],
     "fix": {"gabrial": "Gabriel"}}
  ]
}
```
