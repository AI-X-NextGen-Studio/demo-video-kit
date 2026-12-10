# Plan: <project> showcase video (portrait)

## In short

A fill-in plan for a portrait showcase video: the brief, the decisions, a storyboard with one row per step, the
voice, what to drop if time runs short, and the checks before hand-off. Fill it in before writing any code; the
recording script is then a translation of the storyboard.

## Contents

- [The brief, verbatim](#the-brief-verbatim)
- [What gets delivered](#what-gets-delivered)
- [Decisions](#decisions)
- [What must work before recording](#what-must-work-before-recording)
- [Storyboard](#storyboard)
- [Voice](#voice)
- [Cut line](#cut-line)
- [Verification](#verification)
- [Terms used here](#terms-used-here)

Fill this in before writing the recording script. Anything marked *(to confirm)* is a guess until a first
headless pass of the script proves it.

## The brief, verbatim

Paste the request exactly as it was given. Re-read it before you call the video done.

## What gets delivered

One file, `<Project>_Showcase_Video_portrait.mp4`: 1080 × 1920, H.264 yuv420p, 30 fps, AAC, about 3 minutes,
no metadata tags. Beside it: `captions.vtt`, `transcript.md`, one still per step, and the recording script.
Delivered to: <where the displays play from>. Who uploads it: <name or role>.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Frame | 1080 × 1920 portrait | Vertical displays |
| Length | About 3 min, title card first, closing card last | Visitors walk up mid-play; it loops |
| Sound | Narration **and** burned-in captions | Displays are often muted |
| Voice | <provider and voice>, chosen after listening to a test line | Fits the audience |
| Data shown | <real, synthetic, or recorded sample>; label on screen: "<label>" | Honesty about what is real |
| Names on screen | <who is credited, and anyone who must not appear> | |

## What must work before recording

- [ ] The app runs from a pinned commit, seeded with demo data.
- [ ] Every page and selector in the storyboard exists *(first headless pass)*.
- [ ] Any AI or external call answers within <n> seconds; the script checks it really answered.
- [ ] Keys are read by name from the environment or a gitignored file, never pasted or printed.

## Storyboard

Areas from the brief: **D** demonstration · **F** key feature · **I** people interacting with the system · **H** highlight.

| # | Area | Page and action | Must see, or the run fails | Caption (≤ 14 words) | Spoken line | Numbers from |
|---|---|---|---|---|---|---|
| 0 | – | Title card | – | | | – |
| 1 | I | | | | | |
| 2 | F | | | | | run / verified doc |
| 3 | D | | | | | |
| … | | | | | | |
| n-1 | H | Highlights card | – | | | verified doc |
| n | – | Closing card (team, thanks) | – | | | – |

Wording rules: one name per thing, the same name in caption and narration; no claim the screen does not show;
simulated results always say "simulated".

## Voice

- Provider: <ElevenLabs / local TTS / none>. Voice: <name, id>. Settings: <stability, similarity, style>.
- Test line generated in 2–3 voices and listened to by: <person>.
- Spoken lines written the way they are said (numbers and acronyms spelt out).
- Budget: about <n> characters for the script, plus retakes.

## Cut line

If time runs short: which steps are dropped first, and which must stay. A step whose live part fails twice in a
row is dropped on its own; no caption ever claims something that did not happen.

## Verification

- [ ] ffprobe: 1080 × 1920, 30 fps, H.264 + AAC, length in range, no tags.
- [ ] Timeline check passed (no narration overlaps the next step; captions readable).
- [ ] Every still looked at: caption matches the picture, nothing cut off, label present.
- [ ] Narration transcribed; misread lines rewritten.
- [ ] Loudness −16 LUFS ± 1, true peak ≤ −1.5 dB.
- [ ] Names and keys scan: nothing that must not ship.
- [ ] Someone listened to the whole thing once, with sound.
- [ ] Played once on (or like) the real display.

## Terms used here

- **Headless pass**: a run of the recording script with no visible browser and no narration, to prove every page and selector exists.
- **LUFS**: loudness units relative to full scale; −16 LUFS is a common level for online video.
- **Selector**: the address of an element on the page (for example `#save-button`) that the script clicks or reads.
- **Stand-in**: placeholder content shown on screen; caption it as such.
