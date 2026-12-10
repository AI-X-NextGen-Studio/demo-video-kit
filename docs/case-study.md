# Case study: the CareSignals showcase video

## In short

The CareSignals video is a portrait, narrated, captioned walkthrough of the app's final version on synthetic
data, recorded by a script rather than by hand. What made it work: checks that stop the recording when the
screen does not match the caption, slow model waits cut and marked on screen, numbers taken only from verified
sources, and a voice chosen for the audience and checked by transcription.

## Contents

- [The brief](#the-brief)
- [What the video shows](#what-the-video-shows)
- [Decisions that mattered](#decisions-that-mattered)
- [Voice](#voice)
- [Verification before hand-off](#verification-before-hand-off)
- [The second round](#the-second-round)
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
| Highlights card | Verified project figures, each drawn as what it counts (cells for tests and percentage points, pixels for model calls), revealed as the narrator says them | Highlight |
| Closing card | "The model proposes. People decide.", then the team and thanks | – |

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
