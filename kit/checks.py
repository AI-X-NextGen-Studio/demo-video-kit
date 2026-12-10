"""Checks a person cannot skip by "just watching it once".

- `check_narration()`  transcribes every clip with faster-whisper and compares it with the script. Text-to-
  speech misreads numbers, acronyms and product names; a word error rate over about 10 % on a line means
  rewrite that line (spell numbers out, write acronyms the way they are said) and regenerate it.
- `word_timings()`  when each word is said in a clip, to time a card's animation to the narration or to check
  that narration and captions line up.
- `scan()`  looks for strings that must never ship (a person's name, a key, a private URL) in the files you
  hand over and in the video's bytes.

faster-whisper can live in a different Python from the recorder. Point WHISPER_PYTHON at it, e.g.
`WHISPER_PYTHON=/path/to/python3 python examples/record_sample.py --check-voice`.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

_TRANSCRIBE = r"""
import json, sys
from faster_whisper import WhisperModel
model = WhisperModel("base.en", device="cpu", compute_type="int8")
out = {}
for path in sys.argv[1:]:
    segments, _ = model.transcribe(path, beam_size=5, language="en")
    out[path] = " ".join(s.text.strip() for s in segments)
print(json.dumps(out))
"""


def transcribe(wavs: list[str], python: str | None = None) -> dict:
    python = python or os.environ.get("WHISPER_PYTHON") or sys.executable
    r = subprocess.run([python, "-c", _TRANSCRIBE, *wavs], capture_output=True, text=True,
                       env={**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"})   # torch and ctranslate2 each bring OpenMP
    if r.returncode != 0:
        raise SystemExit("transcription failed (is faster-whisper installed for that Python?):\n" + r.stderr[-800:])
    return json.loads(r.stdout.strip().splitlines()[-1])


_WORDS = r"""
import json, sys
from faster_whisper import WhisperModel
model = WhisperModel("base.en", device="cpu", compute_type="int8")
out = {}
for path in sys.argv[1:]:
    segments, _ = model.transcribe(path, beam_size=5, language="en", word_timestamps=True)
    out[path] = [[w.word.strip(), round(w.start, 2), round(w.end, 2)] for s in segments for w in s.words]
print(json.dumps(out))
"""


def word_timings(wavs: list[str], python: str | None = None) -> dict:
    """{wav: [[word, start, end], ...]}, seconds from the start of each clip."""
    python = python or os.environ.get("WHISPER_PYTHON") or sys.executable
    r = subprocess.run([python, "-c", _WORDS, *wavs], capture_output=True, text=True,
                       env={**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"})
    if r.returncode != 0:
        raise SystemExit("word timings failed (is faster-whisper installed for that Python?):\n" + r.stderr[-800:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def words_of(text: str) -> list[str]:
    text = re.sub(r"(\d),(\d)", r"\1\2", text.lower())
    return re.findall(r"[a-z0-9']+", text)


def wer(ref: list[str], hyp: list[str]) -> float:
    d = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, h in enumerate(hyp, 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r != h))
            prev, d[j] = d[j], cur
    return d[len(hyp)] / max(1, len(ref))


def check_narration(beats: list[dict], clips: dict, python: str | None = None) -> list[dict]:
    """[{id, wer, heard}] for every beat that has a clip. Digits versus spelt-out numbers count as errors:
    read the `heard` text before you rewrite a line."""
    voiced = [b for b in beats if clips[b["id"]]["wav"]]
    heard = transcribe([clips[b["id"]]["wav"] for b in voiced], python)
    return [{"id": b["id"], "wer": round(wer(words_of(b["spoken"]), words_of(heard[clips[b["id"]]["wav"]])), 3),
             "heard": heard[clips[b["id"]]["wav"]]} for b in voiced]


def scan(paths: list[Path], needles: list[str]) -> list[str]:
    """Every (file, needle) where a forbidden string appears, case-insensitive. Binary files are read too."""
    hits = []
    low = [n.lower().encode() for n in needles if n]
    for p in paths:
        data = p.read_bytes().lower()
        hits += [f"{p}: {n.decode()}" for n in low if n in data]
    return hits
