# Video types

Find the type, use its row, then adjust to what the video really has. Counts are ceilings to choose from, not targets. Lengths are after cutting. These numbers are working starting points: replace them with the user's own results as soon as there are some.

| Type | Look for | Length | Ceiling | Settings | Layout |
|---|---|---|---|---|---|
| Stand-up, comedy show | One full joke: setup, turn, punchline, laugh. Crowd work. Impressions | 20-45 s | 1 per 5 min | `gap` 0.8, `post` 0.5, `laugh_tail` 0.6 | track |
| Podcast, interview | A strong claim, confession, disagreement, number, or story with a twist | 25-55 s | 1 per 8 min | `gap` 0.4, `post` 0.15 | track, use `x` to choose the speaker |
| Live stream, gaming | Loud reaction, fail, win, argument, surprise guest or chat moment | 15-40 s | 1 per 15 min | `gap` 0.6, `post` 0.3 | split: face cam on top, game below |
| Sports, fights | The finish, the near miss, the reaction right after, the walk-out, the quote | 10-30 s | 1 per 8 min | segment `gap` null | track or fit |
| Film, series, trailer | One scene with a question in it. Stop before the answer | 20-50 s | 1 per 10 min | segment `gap` null | track, fit for wide shots |
| Music, performance | The hook or drop, crowd singing, a mistake, a talk between songs | 12-30 s | 1 per song | segment `gap` null, `caption` none or lyrics only if the brief supplies them | track |
| Talk, education, business | One useful rule, a mistake to avoid, before and after, a surprising number | 25-55 s | 1 per 6 min | `gap` 0.35, `post` 0.12 | track, fit when slides matter |
| Vlog, challenge, reality | The moment the plan breaks, a big reveal, a money amount, an argument | 20-45 s | 1 per 6 min | `gap` 0.5, `post` 0.25 | track |
| Product, app, brand | The problem, then the result on screen in the first 3 seconds | 15-30 s | as the brief says | `gap` 0.3, `post` 0.12 | fit or split |

## How to use the reactions list

- **Comedy:** a long laugh is the end of a joke. Go back to where that joke's topic starts, then remove every line the punchline doesn't need. Two laughs close together often make a better clip than one long laugh.
- **Podcast:** few reactions show up. Search the transcript for sentences that sound wrong, brave or private, and for "nobody", "never", "the truth is", "I lost", "I was scared", money and ages.
- **Streams:** the loudest point is usually the reaction. Start 3-6 seconds before it so viewers see the cause.
- **Sports:** check stills. Commentators get loud for replays too.

## Moments to skip

- Makes the client look bad, or makes a rival look like the winner
- Needs the previous ten minutes to make sense
- Ends without a payoff
- Someone else's music, broadcast or logo in the frame
- Jokes or claims about a protected group, a tragedy or a private person that would read badly alone, even if fine in the full show
- Anything the brief bans

## Choosing clip 1

Pick the clear one, not the cleverest: one person, one idea, a big reaction, under 35 seconds. It sets the pattern for the rest, so it should be easy to judge.
