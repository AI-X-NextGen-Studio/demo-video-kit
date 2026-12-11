# demo-video-kit

A small kit for making a narrated, captioned, subtitled, portrait (1080 × 1920, or 4K at 2160 × 3840) demo video of a web app, with a script instead of a screen recorder. It was built while making the CareSignals video for the AIML 4970 capstone showcase, and it is shared so other teams can make theirs the same way.

## In short

A Python script drives your app in a real browser, records every frame in portrait, and adds captions, a visible cursor, outlines and a "Wait shortened" badge where a slow step was cut. A voice reads one line per step (ElevenLabs if you have a key, otherwise your computer's own text-to-speech, otherwise captions only), and subtitles show every spoken word in a band at the top (where people read a tall portrait display), or at the bottom or any height if you choose. ffmpeg then joins it all into one MP4 that plays well on a vertical display, with or without sound. Start with `examples/record_sample.py`, which records a 30-second demo of a sample app; then copy it and change the steps for your project.

## Contents

- [What you get](#what-you-get)
- [Quick start](#quick-start)
- [The process, step by step](#the-process-step-by-step)
  1. [Plan](#1-plan)
  2. [Set up](#2-set-up)
  3. [Navigate and interact](#3-navigate-and-interact)
  4. [Capture in portrait](#4-capture-in-portrait)
  5. [Edit: captions, cut waits, cards](#5-edit-captions-cut-waits-cards)
  6. [Voice](#6-voice)
  7. [Assemble](#7-assemble)
  8. [Verify](#8-verify)
  9. [Deliver](#9-deliver)
- [Changing the voice or the cards after recording](#changing-the-voice-or-the-cards-after-recording)
- [Subtitles: choosing where they go](#subtitles-choosing-where-they-go)
- [Generated footage for a closing shot](#generated-footage-for-a-closing-shot)
- [Tools used](#tools-used)
- [How we used Claude Code](#how-we-used-claude-code)
- [If your project is not a web app](#if-your-project-is-not-a-web-app)
- [Troubleshooting](#troubleshooting)
- [Terms used here](#terms-used-here)

## What you get

| Path | What it is |
|---|---|
| `templates/plan.md` | A plan and storyboard to fill in before you write any code. |
| `kit/recorder.py` | Drives the browser: captions, cursor, typing, clicks, outlines, cut waits, on-screen checks; captures frames. |
| `kit/voice.py` | One narration clip per step: ElevenLabs, macOS `say`, `espeak-ng`, `piper`, Windows speech, or none. Cached. |
| `kit/cards.py` | Title and closing cards, written as HTML. |
| `kit/subtitles.py` | Subtitles: every spoken word, timed from the narration, in a band at the height you choose. |
| `kit/footage.py` | Optional: a short generated video clip (Replicate) cut into frames to play behind a card. |
| `kit/assemble.py` | Timeline, audio mix and loudness, encoding (1080 × 1920 or 2160 × 3840), subtitle overlay, captions file, transcript, stills, freeze check. |
| `kit/checks.py` | Transcribes the narration to catch misread words; scans files for names or keys that must not ship. |
| `examples/record_sample.py` | A complete script for the sample app. Copy this for your project. |
| `examples/sample_app/` | A one-page sample app with a slow step to cut. |
| `docs/case-study.md` | How the CareSignals video was planned and made. |

## Quick start

macOS or Linux, with Python 3.10 or newer and ffmpeg installed (`brew install ffmpeg`, or `apt install ffmpeg`):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium
.venv/bin/python examples/record_sample.py            # narration from the best voice available
open out/stills/contact-sheet.jpg                     # look at one frame per step (Linux: xdg-open)
```

The video is `out/sample_demo.mp4`, about 30 seconds. On Windows, use `.venv\Scripts\python` and the same commands.

Useful options: `--voice none` (captions only), `--voice say` (macOS voice), `--voice elevenlabs`, `--check-voice` (transcribe the narration and compare it with the script), `--subtitles bottom` (or `top`, the default, `middle`, a pixel row such as `840`, or `none`), `--logo path/to/logo.png` (shown at the right of the subtitle band), `--scale 2` (a 2160 × 3840 file for 4K portrait displays).

## The process, step by step

### 1. Plan

Fill in `templates/plan.md` before writing code. The decisions that matter most:

- **Who watches, and how.** At a showcase, people walk up mid-video, often with the sound off. So: about 3 minutes, a title card first and a closing card last so it loops cleanly, and captions burned into the picture so it makes sense muted.
- **Portrait.** Vertical displays need a true 1080 × 1920 video, not a landscape one turned on its side.
- **The storyboard.** One row per step: the page and action, what must be on screen (the run fails if it is not), the caption (at most 14 words), and the spoken line. Cover the brief's areas: the system actually running, its key features, how people interact with it, and the highlights.
- **Numbers.** Every number on screen is either read from the run or copied from a document you already verified. Never type a number into a caption from memory.
- **Honesty.** If the data is synthetic or results are simulated, say so on screen the whole time (the caption band has a label line for this). If a feature depends on an AI model, make the script check that the model really answered, and stop otherwise.

### 2. Set up

- A Python virtual environment with Playwright (see Quick start). Pin the version (`requirements.txt`) so a re-recording behaves the same.
- ffmpeg and ffprobe on the PATH.
- Your app running locally, seeded with demo data. Record a pinned version: if your repository is busy, use `git worktree add --detach ../my-app-video <commit>` to get a separate copy of that commit without touching your working folder.
- A laptop on mains power. The recorder keeps a Mac awake while it runs and stops with an error if the machine slept anyway.

### 3. Navigate and interact

`kit/recorder.py` wraps Playwright with the actions a viewer needs to see:

| Call | What the viewer sees |
|---|---|
| `rec.beat("id", action=...)` | The step's caption, the actions, then a hold until the narration ends (and long enough to read the caption). |
| `rec.goto("/path")` | The page loads. |
| `rec.type("#field", "text")` | The cursor moves to the field, then the text types in, a little faster than a person. |
| `rec.click("#button")` | The cursor moves, presses, clicks. `navigates=True` waits for the next page. |
| `rec.choose("#select", "value")` | A dropdown choice. |
| `rec.highlight(sel, 1.6)` / `rec.show(sel, 2.0)` | An orange outline; `show` scrolls the element into view first. |
| `rec.expect("text", "what")` | Nothing visible. The run stops if the text is not on the page. |
| `rec.wait_text(sel, test, "what")` | Waits for a result (for example a model's answer) and stops the run if it never comes. |

Write your story as a function of beats, like `story()` in `examples/record_sample.py`. Use selectors that do not change between runs (ids, form names), and make each beat check what its caption claims. A run that fails is cheap; a video whose caption does not match the picture is not.

### 4. Capture in portrait

- The browser window is 1080 × 1920 and the page is zoomed to 1.5×, so your app lays out about 720 px wide and every frame is already at the video's size, sharp.
- With the zoom, the browser still reports a 1080 px window, so an app's own phone layout does not switch on by itself. If your app has one, pass its rules in `extra_css` (`kit.overlay.media_rules()` copies a `@media (max-width: …)` block out of your stylesheet).
- Frames come from Chrome's own screencast (`Page.startScreencast` over the DevTools protocol), each with the time it was drawn. That is what lets a slow step be cut later.
- We tried a 720 × 1280 window at 1.5× pixel density instead: the layout is right, but the screencast then delivers 720 × 1280 frames, which look soft when scaled up.

### 5. Edit: captions, cut waits, cards

- **Caption band.** A dark band at the bottom with a small label line (for example "Synthetic data · simulated results") and the caption in large type. It is part of the page, so it is in every frame. With subtitles at the top it is hidden, since the subtitles carry every word.
- **Cut waits.** Wrap a slow step in `with rec.trim():`. The wait is removed from the timeline (the first 0.4 s is kept, so the click is seen to happen), and a "Wait shortened" badge shows for a moment after the cut, so the viewer is never misled about speed.
- **Cards.** The title and closing cards are HTML pages rendered at 1080 × 1920 (`kit/cards.py`). This is the one place you fully control the look: give it your project's own identity rather than a template's. Check that the fonts you named really rendered; a misspelt font falls back silently.
- **Animated cards.** A card can move: give its page a `render(t)` function that sets every element for time t, and capture it with `render_animated()` (the sample's title card does this). Frames are taken one by one, so the motion is exact on any machine and can land on a narrated word (`kit.checks.word_timings()` tells you when each word is said). Use one moment per card, tied to what the card means. In the CareSignals video, the title card types out a reminder the model drafted, ticks off "passed the automatic checks", and turns it from a grey dashed draft into solid ink as the narrator says "people decide". The highlights card shows a million synthetic members as 100 figures (each one stands for 10,000), and fills them as the narrator says how many matched: 86, then 98.
- **Make the cards yours.** Our first cards were a dark gradient with big numbers and small labels, and the owner rightly called them unoriginal. What fixed it was starting from the project's own material, not from a slide template: the app's own colours, a real output of the system, and the project's one idea (the model proposes, people decide).
- **Numbers an audience can read.** Our second highlights card drew each figure to scale (pixels for model calls, cells for tests). It was accurate and still cryptic: a visitor walking past cannot decode a large number or a legend. The third version keeps one comparison and shows it as people: 100 figures, 86 filled, then 98, each line saying in plain words what the number counts.
- **Subtitles.** Every spoken word, in a band over the video (`kit/subtitles.py`); where the band goes is one setting. See [Subtitles: choosing where they go](#subtitles-choosing-where-they-go).
- **A closing shot.** The CareSignals video ends on ten seconds of generated footage (an older adult's hands picking up a phone that has just lit up), a line of text over it, then the credits over the same footage, blurred. See [Generated footage for a closing shot](#generated-footage-for-a-closing-shot).

### 6. Voice

Narration is made **before** recording, so each step holds exactly as long as its line. Clips are cached by a hash of the text and the voice settings: re-recording the screen never pays for the audio again, and changing one line regenerates only that line.

| Provider | When it is used | Notes |
|---|---|---|
| ElevenLabs | `ELEVENLABS_API_KEY` is set | The most natural. Costs characters on that account (about 2,500 for a 3-minute script). Model `eleven_multilingual_v2`. |
| macOS `say` | On a Mac, no key | Free and offline. Robotic; pick a voice with `TTS_VOICE` (list them with `say -v '?'`). |
| `piper` | `PIPER_MODEL` points to a voice file | Free, offline, neural. Good on Linux and Windows. |
| `espeak-ng` | Linux | Free, clear, very robotic. |
| Windows speech | Windows, through PowerShell | Free. |
| None | `--voice none` | Captions only; each step holds for its reading time. |

What has been run so far: ElevenLabs (the kit's own call on a test line, and the same settings for the whole CareSignals video), macOS `say` and `--voice none` with the sample app end to end, and the word timings for animated cards. Subtitles have been run with the sample app at the bottom (1080 × 1920), at the top with a logo (2160 × 3840), and at the top as the default, with the caption band hidden (1080 × 1920). From `kit/footage.py`, the free model lookup and the frame cutting have been run; `generate()` sends the same request that made the CareSignals clips, but has not itself been run, since each run is paid. Not yet run: `piper`, `espeak-ng` and Windows speech. If one of those fails for you, the error names the provider; fixes are welcome.

**Choose the voice for the audience.** Our first pick, a firm, deep narrator voice, did not suit an app about health reminders; we replaced it with a calm, friendly, gender-neutral voice. The kit's default is the ElevenLabs premade voice "River" (`SAz9YHcvj6GT2YYXdXww`) with stability 0.6, similarity 0.75, style 0.1 and speaker boost on, which gives an even, soft delivery. Alternatives worth trying: "Sarah" (`EXAVITQu4vr4xnSDxMaL`, warm, reassuring) and "Matilda" (`XrExE9yKIg1WjnnlVkGX`, upbeat). Generate one test line in two or three voices and **listen** before you generate the whole script.

**Choosing when you cannot listen.** An AI assistant cannot hear the voice, so do not let it pick one blind. Our first pick, chosen by label, was wrong for the audience. For the second, we generated the same line in three candidate voices (about 190 characters each), measured their pitch and pace, checked each with a transcription, and kept the samples so a person could listen in 30 seconds. "River" came out at a median pitch of about 176 Hz, between typical male and female ranges, with little pitch movement: calm. Lines that still came out fast (over about 180 words a minute) were made again with ElevenLabs' `speed` setting at 0.88.

**Write the spoken line the way it is said.** Text-to-speech misreads numbers, acronyms and product names. Spell big numbers out, with no commas inside them ("fifteen thousand four hundred and sixty-four": with a comma after "thousand", two voices read it as "15,000, 464"), write acronyms as words or letters the way a person says them, and split a product name if it is read as one odd word. Keep the written forms in the captions.

**Keys.** Put the key in your shell's environment or a gitignored `.env` file and read it by name. Never paste it into a chat, print it, or commit it.

### 7. Assemble

`kit/assemble.py` does this; the settings are here so you can reuse them elsewhere:

- **Timeline:** cards, then every captured frame minus the cut waits, then the closing cards. The ffmpeg concat demuxer shows each frame for exactly as long as it was on screen, so the video plays at the speed the app really ran.
- **Picture:** `scale=1080:1920:in_range=pc:out_range=tv,fps=30,format=yuv420p`, then `libx264 -crf 18 -preset slow`, BT.709 colour tags. The range conversion matters: screenshots are full-range, and skipping it gives washed-out or crushed colour on TVs.
- **Sound:** each clip placed at its step's start + 0.3 s, mixed with `amix normalize=0` (so clips keep their level), two-pass `loudnorm` to −16 LUFS (true-peak target −4.5 dB: AAC encoding raised one of our cuts' peak by 2 dB, and the finished file should stay at or below −1.5 dB), and 0.3 s fades at both ends so the loop does not click. AAC 160 kbit/s.
- **File:** `-map_metadata -1` and bitexact flags (no encoder or file-name tags), `+faststart` (plays before it has fully loaded).
- **Subtitles:** the band pictures are laid over the frames with ffmpeg's `overlay` filter, in RGB, then converted to TV-range BT.709 once. This needs no `subtitles` or `drawtext` filter, which many ffmpeg builds (Homebrew's included) leave out.
- **4K portrait:** `--scale 2` writes 2160 × 3840. The recorded frames are enlarged with Lanczos; the subtitle bands are drawn at full size, so their text stays sharp. Keep 30 fps for a 60 Hz display: each frame is shown for exactly two refreshes.

Alongside the MP4: `captions.vtt` (for players that show captions), `transcript.md` (caption and narration per step), and `summary.json` (timings, checks, and anything your story recorded).

### 8. Verify

Nobody watches a 3-minute video closely five times. The kit checks what a quick watch misses:

- `ffprobe`: 1080 × 1920, 30 fps, H.264 and AAC, the expected length.
- **Timeline:** no narration runs into the next step; every caption is up long enough to read; the length is inside your window. The run stops if not.
- **Freeze:** the longest stretch of identical frames. A stalled capture shows up here.
- **Stills:** one frame per step plus a contact sheet in `out/stills/`. Look at every one: is the caption about what is on screen, is anything cut off, is the label there?
- **Narration:** `--check-voice` transcribes every clip with faster-whisper and compares it with the script. In our own test, macOS `say` turned "in plain words" into "and play in words"; this is the check that catches it. Read the heard text before rewriting a line: "13,912" heard for "thirteen thousand…" counts as a difference but is fine.
- **Loudness:** −16 LUFS integrated, true peak at or below −1.5 dB.
- **Subtitles:** `captions.vtt` holds every subtitle with its start and end time (`summary.json` says where the band went). Look at a still from the middle of a few steps: the band at the height you chose, the text on at most two lines, and nothing the viewer needs hidden under it. With faster-whisper installed, a step's first subtitle comes up with its narration and each later one 0.12 s before its first word is said.
- **Leaks:** `kit.checks.scan()` searches the files you hand over, and the video's bytes, for names, keys or private addresses that must not ship.

### 9. Deliver

Put the MP4 where the displays play from (for the showcase, the shared OneDrive folder). If a display can only take landscape files and rotates them itself, make a rotated copy: `ffmpeg -i video.mp4 -vf transpose=1 -c:a copy video_rotated.mp4`. Only do this if the display needs it.

## Changing the voice or the cards after recording

You do not need to record again to change the narration or the cards. Keep the recorded take: its frames folder, the list of frames with their durations (`frames.txt`), and where each step starts (`summary.json`). Then make the new clips, check that each one still fits the time its step has on screen (the timeline check does this), render the new cards, and run the assembly again with the same live frames. This is how the CareSignals video got a new voice and new cards in about four minutes of processing, keeping the approved footage exactly as it was. If a new clip is longer than its step allows, shorten the line or record that take again.

If a card's motion follows the narration's word timings, work out when the animation ends from those timings too, not from a fixed length: a slower voice otherwise freezes the card before its last element appears. This happened to our second voice's highlights card, and the fix was to compute the end from the last cue.

## Subtitles: choosing where they go

Subtitles show every word the narrator says, in a dark band 200 pixels tall across the frame, with your label line above the words and, if you want, a logo at the right. They are timed from when each word is said (faster-whisper word timings); without faster-whisper, the words are spread evenly over each clip.

Where the band goes is one setting: `--subtitles` on the command line, or `SUBTITLES` at the top of your copy of `examples/record_sample.py`.

Put it at the top unless you have a reason not to. A portrait display at a showcase is taller than the people in front of it: they read the top, the bottom is below eye level, and anyone standing closer hides it. If the top is not possible, keep the band within the top quarter of the frame (a pixel row of 480 or less). The CareSignals video was first made with the band at the bottom, and its owner's verdict was that no one could read it there.

| Setting | Where the band goes | What else changes |
|---|---|---|
| `top` (default) | The top 200 pixels | The app is recorded starting below the band (`Recorder(clear_top=200)`) and the cards' content moves down, so nothing is hidden. The caption band at the bottom is hidden, so the subtitles are the only words on screen. A header your app pins to the top of the window stays under the band. |
| `bottom` | The bottom 200 pixels | It covers the caption band, so the viewer sees the spoken words where the captions were. |
| `middle` | Centred vertically | Nothing moves: the band sits over the app. Use it only where your app leaves that area empty. |
| a number, e.g. `840` | The band's top edge at that pixel row (0 to 1720, in 1080 × 1920 terms) | As for `middle`. |
| `none` | No subtitles | Captions only, as before. |

Moving the band between `bottom`, `middle` and a pixel row changes only the assembly: the band is laid over the finished frames, so a kept take can be assembled again with the band elsewhere (see [Changing the voice or the cards after recording](#changing-the-voice-or-the-cards-after-recording)). Moving it to or from `top` changes how the app is laid out, so record again (the sample takes about a minute). A take already recorded with the caption band at the bottom can still go to the top without recording: move every recorded frame down 200 pixels, so the caption band falls off the bottom and the band covers none of the app (`ffmpeg -i frame.jpg -vf crop=1080:1720:0:0,pad=1080:1920:0:200`, scaled by 2 for 4K), and move the cards' content down the same way. That is how the CareSignals video was changed the day before the showcase.

Subtitles show the spoken words, so a number spoken as "fifteen thousand four hundred and sixty-four" would be shown that way. Pass `written` pairs to `cues_for()` to show "15,464" instead, or to write a product name as one word.

In code:

```python
from kit.subtitles import band_list, band_top, cues_for, render_bands
subs = cues_for(placed, total, LEAD, word_timings(wavs), logo=True)      # [{start, end, text}]
made, crowded = render_bands(browser, subs, OUT / "bands", LABEL, "top", logo=Path("logo.png"), scale=1)
assemble(items, placed, total, final, subtitles=(band_list(subs, made, total, OUT / "bands.txt"), band_top("top")))
```

## Generated footage for a closing shot

The CareSignals video closes on generated footage rather than a still card: ten seconds of an older adult's hands at a kitchen table, a phone beside them lighting up, played 15 % slower. The line "The right reminder, in words a person approved." fades in over it, and then the credits appear over the same footage, blurred and darkened. `kit/footage.py` has the two steps: `generate()` asks a video model on Replicate for the clip, and `frames()` cuts it into 1080 × 1920 frames at 30 fps that `render_animated(..., backgrounds=...)` plays behind a card.

- **Model and settings used:** `kwaivgi/kling-v3-omni-video`, mode `pro`, 10 seconds, aspect ratio `9:16`, no generated audio. It returned 1080 × 1920 at 24 fps after about two minutes of compute.
- **Make two, choose one.** We generated two clips from different prompts and chose by looking at frames from across each one. Check the whole clip: in ours, the generated person's eye and nose showed in the top corner for the first two and a half seconds, although the prompt asked for the shoulders down. We shaded that corner of the card rather than cut the moment the phone lights up.
- **The prompt goes to an outside service.** Describe the scene only: no names of people, the project, the sponsor or places. Ask for no text and no logos (generated lettering comes out as gibberish), keep faces out of frame, and turn screens away from the camera.
- **Say that it is generated.** The credits say so, and that it shows no real person.
- **Cloudflare.** Replicate's API refused requests that carried a default client signature ("The site owner has blocked access based on your browser's signature"). Sending a `User-Agent` of your own fixed it. `model_info()` is a free request that checks your token and the header before you pay for a generation.

## Tools used

Versions are the ones used for the CareSignals video, checked on that machine.

| Stage | Tool | What it did | Version |
|---|---|---|---|
| Planning | Claude Code, plan mode | Turned the brief into a plan and storyboard before any code; a separate reviewer pass checked the plan and the finished work | Claude Code CLI |
| Planning | Claude Code skills | `frontend-design` for the cards, `accessibility-pass` for the hand-off README | — |
| Pinned version | git worktree | A separate, detached copy of the final commit, so the main working folder stayed untouched | git |
| Navigation and interaction | Playwright for Python | Drove the app: typing, clicks, waits, on-screen checks | 1.59.0 |
| Browser | Chromium (Playwright's build) | Rendered the app; its DevTools screencast supplied the frames | build 1217 (Chrome 147) |
| Capture | Chrome DevTools Protocol `Page.startScreencast` | Timestamped JPEG frames at 1080 × 1920 | — |
| Overlay | Injected JavaScript and CSS | Caption band, cursor, outlines, "Wait shortened" badge | — |
| Cards | HTML rendered by Chromium, animated with a `render(t)` function captured frame by frame | Title, highlights and closing cards | — |
| Typefaces | Avenir Next, Avenir Next Condensed and Iowan Old Style (installed with macOS) | Cards; checked in the browser that each one rendered | — |
| Voice | ElevenLabs text-to-speech API | One clip per step, cached | model `eleven_multilingual_v2` |
| Voice choice | ElevenLabs voice list, three sample lines, pitch and pace measured with NumPy | Picked a calm, friendly, gender-neutral voice without being able to listen | NumPy 2.4 |
| Voice check | faster-whisper, model `base.en` | Transcribed each clip to catch misread words; word timings timed the card animations and checked sync | 1.2.1 |
| Re-assembly | The kept take (frames, timings) plus ffmpeg | Swapped the voice and the cards without recording again | — |
| Subtitles | Band pictures rendered by Chromium, laid over with ffmpeg `overlay`; timed from faster-whisper word timings | Every spoken word on screen, at the height chosen | — |
| Closing footage | Replicate API, model `kwaivgi/kling-v3-omni-video` | Ten seconds of generated footage behind the closing line and the credits | — |
| Editing and encoding | ffmpeg and ffprobe | Timeline, cuts, audio mix, loudness, H.264 encode, stills, freeze check | 8.1.2 |
| Keep awake | `caffeinate` (macOS) | Stopped the laptop sleeping mid-recording | macOS built-in |
| Language | Python | Everything above | 3.12 |

## How we used Claude Code

- **Plan first, then execute.** We gave it the showcase brief word for word and asked for a plan only. Questions about the plan (what about the model calls? what about the voice-over?) were settled before any code; then it carried out the approved plan.
- **Make it prove each step.** The recording script asserts what each caption claims (a count, a status, that a model really answered). Failed runs were fixed and re-recorded rather than shipped.
- **Make it look.** It extracted one still per step and read them, along with frames around every cut, before calling the video done.
- **Make it listen, indirectly.** Since it cannot hear, it transcribed the narration and compared word timings with the captions. That caught a number read as nonsense. It still cannot judge whether a voice suits the audience: a person has to listen.
- **Work in parallel.** A separate agent wrote this kit while the main session redesigned the cards and changed the voice. Each got a narrow brief: what to build, where, and what must stay out.
- **Get a second opinion.** A reviewer pass before choosing the approach and again before calling the work done caught things like "back up the approved take before you touch anything".
- **Keep secrets out of the conversation.** Keys were read from files by name inside the scripts and never printed or pasted.

## If your project is not a web app

For a robot or a device, film it with a phone held upright (1080 × 1920). You can still use the rest of the kit: write the plan, make the narration clips with `kit/voice.py`, render the cards with `kit/cards.py`, and lay subtitles over the footage with `kit/subtitles.py` and the overlay in `kit/assemble.py` (ffmpeg's own `subtitles` filter needs libass, which many builds leave out). Cut dead time with ffmpeg's `trim` filters and say so on screen, as the badge does here.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` | Another program has the port. The sample uses any free port by default; for your app, pick another with `--port`. |
| The video is a series of stills | `time.sleep` was used inside the story. Use `rec.page.wait_for_timeout(ms)`: frames only arrive while Playwright waits on the browser. |
| "the machine slept" | Plug in, keep the lid open, record again. |
| Narration overlaps the next step | `check_timeline` names the step. Shorten its spoken line, or give the step more to show. |
| Colours look washed out on a TV | You skipped `in_range=pc:out_range=tv`. |
| A word is misread | Rewrite the spoken line the way it is said, then run again (only that clip is regenerated). |
| faster-whisper is in another Python | `WHISPER_PYTHON=/path/to/python3 python examples/record_sample.py --check-voice`. |
| `No such filter: 'subtitles'` or `'drawtext'` | Your ffmpeg was built without them. The kit does not need them: `kit/subtitles.py` draws the band as pictures and ffmpeg's `overlay` lays them on. |
| The subtitle band covers part of the app | Move it (`--subtitles top`, or a pixel row over an empty area), or check that the app is recorded with `clear_top` when the band is at the top. |
| Replicate answers 403, "blocked access based on your browser's signature" | Send your own `User-Agent` header; `kit/footage.py` does. |

## Terms used here

- **Beat**: one step of the video: a caption, a spoken line, and the actions shown while they play.
- **Card**: a full-screen still (title, highlights, credits) rendered from HTML.
- **CDP**: the Chrome DevTools Protocol, the interface Playwright uses to control Chromium; the screencast comes from it.
- **Concat demuxer**: an ffmpeg input that reads a list of files with a duration for each.
- **LUFS**: loudness units relative to full scale; −16 LUFS is a common level for online video.
- **Subtitle band**: a 200-pixel strip across the frame that shows the words being spoken, timed from the narration.
- **Playwright**: a library that controls a real browser from code.
- **Trim**: a slow stretch cut from the video's timeline, marked on screen with a "Wait shortened" badge.
- **Worktree**: a second working folder for the same git repository, checked out at another commit.
