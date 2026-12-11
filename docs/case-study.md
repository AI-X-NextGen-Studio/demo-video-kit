# Case study: the CareSignals showcase video

## In short

The CareSignals video is a portrait, narrated, captioned walkthrough of the app's final version on synthetic
data, recorded by a script rather than by hand. What made it work: checks that stop the recording when the
screen does not match the caption, slow model waits cut and marked on screen, numbers taken only from verified
sources, and a voice chosen for the audience and checked by transcription. The final cut adds subtitles of
every spoken word, a closing shot of generated footage, and a 2160 × 3840 file for the showcase's 4K displays.

## Contents

- [The brief](#the-brief)
- [What the video shows](#what-the-video-shows)
- [Decisions that mattered](#decisions-that-mattered)
- [Voice](#voice)
- [Verification before hand-off](#verification-before-hand-off)
- [The second round](#the-second-round)
- [The third round](#the-third-round)
- [What took the longest](#what-took-the-longest)
- [Terms used here](#terms-used-here)

CareSignals is a capstone project: a console where people plan health-reminder campaigns, an AI model
proposes audiences and message wording, and people check, rate and approve everything before a
(simulated) send. Its showcase video was made with the mechanics in this kit. This page records how,
so other teams can borrow what worked.

## The brief

Each project needed a fully edited video for vertical displays, focused on demonstrations: the system
actually running, its key features, how people interact with it, and its highlights. It had to be
understandable just by watching.

## What the video shows

Just over 3 minutes, 20 steps, recorded live from the final version of the app on synthetic data:

| Steps | What is shown | Brief area |
|---|---|---|
| Title card | A reminder the model drafted in the recorded run types itself in, passes the checks, and turns solid when a person approves it | – |
| Console | The home page: plan, approve, send, review | People |
| Goal → audience | A planner types a goal; the model suggests who to reach; the app counts who is eligible | Feature, people |
| Copilot | The model drafts a message and checks it; a person gives a thumbs-up | Feature, people |
| Campaign at scale | A campaign built over a large synthetic population; every member gets a status and a reason | Demonstration |
| Drafting | The model drafts wording for each age group, without seeing any member record | Feature |
| Checks | Hand-written wording that breaks the rules is held back automatically | Feature |
| Rating | Nobody rates their own request; two people rate, a third approves | People |
| Language hold | Members whose language has no approved wording are held, never sent the wrong one | Demonstration |
| Approval and send | The campaign's creator cannot approve it; someone else does; it goes to a simulated outbox | People, demonstration |
| Result | Messaged members compared with a held-out group (simulated) | Demonstration |
| Safeguards | A planted record is refused before it reaches the model; one switch stops every send; every step is logged | Feature |
| Highlights card | A million synthetic members drawn as 100 figures, each standing for 10,000; 86 fill as the narrator says how many matched the answer key at first, then 12 more for 98 | Highlight |
| Closing | Generated footage of an older adult's hands and a phone that lights up; "The right reminder, in words a person approved."; then the team and thanks over the same footage, blurred | – |

## Decisions that mattered

- **Portrait, natively.** 1080 × 1920 frames from the start (the app zoomed to lay out about 720 px wide),
  not a landscape recording turned sideways.
- **Loops cleanly.** Title card first, closing card last, so a visitor can walk up at any point.
- **Works muted.** Every step has a caption of at most 14 words; the narration adds at most one sentence.
- **Honest labels.** "Synthetic data · simulated results" sits in the caption band for the whole video. A
  stand-in text that nobody had reviewed was captioned as a stand-in.
- **Live model calls, checked.** Each AI step asserted that the answer really came from the model (a new
  call was recorded, and the screen did not show the rule-based fallback). If it had not, the run would
  have stopped rather than caption a fallback as AI output.
- **Waits cut, and said so.** Model answers take seconds. Those stretches were cut from the timeline and a
  "Wait shortened" badge appears right after each cut.
- **Numbers from one source.** Figures read from the run were checked against the verified figures on the
  project's poster; the recording stopped if they differed.
- **A pinned version.** The video was recorded from a separate worktree at the final commit, leaving the
  main working folder untouched.

## Voice

- ElevenLabs narration, one clip per step, generated before recording and cached, so each step's hold
  matched its line exactly. About 2,500 characters per full script.
- One line misread a large number. Spelling it out in words fixed it; transcription with faster-whisper is
  what caught it.
- The first voice chosen, a firm, deep narrator, did not suit an app about health reminders. The lesson:
  choose for the audience (here, calm, friendly, gender-neutral, leaning soft), and have a person listen to a
  test line before generating the whole script.
- The replacement was chosen by generating one line in three voices and measuring pitch and pace, since the
  assistant could not listen. Lines that came out fast were regenerated slightly slower, and every number
  was spelt out in words after the transcription check heard one wrongly.
- An alternate cut in a second voice was made at the same time, so the owner could choose by listening.

## Verification before hand-off

- File: size, frame rate, codecs, length, no tags.
- Timeline: no narration ran into the next step; every caption was up long enough to read.
- One still per step, plus frames around every cut, looked at one by one.
- Narration transcribed, with word timings compared against each caption's start and end.
- Loudness at −16 LUFS.
- A scan of every file handed over, and of the video's bytes, for names and keys that must not appear.

## The second round

The owner's review of the first cut: the walkthrough was good; the title, highlights and closing cards were
unoriginal; the voice was wrong for the application. Both were fixed without recording again: the approved
take's frames and timings were kept, new narration was checked against each step's slot, and new animated
cards were rendered around the same footage. See the README, "Changing the voice or the cards after
recording".

## The third round

The owner's review of the second cut: the new voice was right, but the highlights card was cryptic (large
numbers that a visitor walking past cannot translate), the acknowledgements looked weak, and the closing line
did not land. They asked for a stronger ending built on a short generated clip, for subtitles and the lab's
logo, and gave the displays' size: 2160 × 3840 at 60 Hz. Nothing was recorded again:

- **Highlights.** One comparison instead of four figures, shown as people: 100 figures for a million synthetic
  members, 86 filled, then 98, each line saying in plain words what its number counts, and a note that the
  answer key is a stand-in written for the synthetic data.
- **Closing.** Two clips were generated on Replicate from scene descriptions with no names in them, and one was
  chosen by looking at frames from across each. A new closing line fades in over it; the credits follow over the
  same footage, blurred and darkened, with "Made by" and "With thanks to" set as two clear groups, the logo, and a
  note that the narration is a synthetic voice and the footage is generated. See the README, "Generated footage
  for a closing shot".
- **Subtitles.** Every spoken word, timed from the narration's word timings, in a band at the top that also
  carries the logo. Numbers the voice spells out are shown as digits. The band was first at the bottom, covering
  the summary captions recorded into the take; the owner's verdict was "subtitles have to be on top ... else no
  one can read", since the displays stand taller than the people reading them. The kept frames were moved down by
  the band's height, so the recorded captions fell off the bottom and the band covers none of the console; no new
  recording was needed. The position is one setting; see the README, "Subtitles: choosing where they go".
- **4K.** The kept frames were enlarged once with Lanczos; the cards and the subtitle bands were rendered at
  2160 × 3840 directly. The file stays at 30 fps, which a 60 Hz display shows evenly.
- **Checks added.** A missing cue word now stops the build instead of leaving a card's animation unfinished, and
  each subtitle's start was compared with when its first word is heard in the finished file.

## What took the longest

- Getting the portrait layout right (zoom versus pixel density; see the README, step 4).
- Making each step hold exactly as long as its narration once waits were cut.
- Keeping the total under 3:30 with all the brief's areas covered: holds were tightened a little at a time,
  never by dropping a check.

## Terms used here

- **faster-whisper**: an open-source speech-to-text library, used here to check what the narration actually says.
- **Held-out group**: members deliberately not messaged, so the messaged group's result can be compared with them.
- **LUFS**: loudness units relative to full scale; −16 LUFS is a common level for online video.
- **Rule-based fallback**: the app's non-AI behaviour when the model does not answer.
- **Worktree**: a second working folder for the same git repository, checked out at another commit.
