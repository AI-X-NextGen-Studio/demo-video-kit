"""Narration: one clip per beat, made before recording so each beat can hold exactly as long as its line.

Providers, in the order `auto` tries them:
- `elevenlabs`  when ELEVENLABS_API_KEY is set. The most natural voice. Costs characters on that account.
- `say`         macOS built-in text-to-speech.
- `espeak-ng`   Linux (`apt install espeak-ng`). Robotic, but clear.
- `piper`       Linux/Windows/macOS neural TTS, offline; needs PIPER_MODEL=path/to/voice.onnx.
- `sapi`        Windows built-in speech, through PowerShell.
- `none`        captions only. The video still works muted; each beat holds for its reading time.

Clips are cached by a hash of (provider, voice, settings, text). Re-recording the screen never pays for
the audio again; changing one line regenerates only that line.

The API key is read from the environment and only ever sent in the request header. Never print it,
paste it into a chat, or commit it.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ELEVEN = {
    # A calm, friendly, gender-neutral premade voice. Alternatives to try: Sarah EXAVITQu4vr4xnSDxMaL
    # (warm, reassuring), Matilda XrExE9yKIg1WjnnlVkGX (upbeat, professional). Listen before you commit.
    "voice_id": os.environ.get("ELEVENLABS_VOICE_ID", "SAz9YHcvj6GT2YYXdXww"),     # "River"
    "model_id": "eleven_multilingual_v2",
    # Higher stability and low style = even, soft delivery. Raise style for a more dramatic read.
    "voice_settings": {"stability": 0.6, "similarity_boost": 0.75, "style": 0.1, "use_speaker_boost": True},
    "format": "mp3_44100_128",
}
WORDS_PER_SECOND_NO_VOICE = 2.5         # reading pace assumed when there is no narration


def pick_provider(requested: str = "auto") -> str:
    requested = os.environ.get("VOICE_PROVIDER", requested)
    if requested != "auto":
        return requested
    if os.environ.get("ELEVENLABS_API_KEY"):
        return "elevenlabs"
    if platform.system() == "Darwin" and shutil.which("say"):
        return "say"
    if shutil.which("piper") and os.environ.get("PIPER_MODEL"):
        return "piper"
    if shutil.which("espeak-ng"):
        return "espeak-ng"
    if platform.system() == "Windows" and shutil.which("powershell"):
        return "sapi"
    return "none"


def _settings(provider: str) -> dict:
    if provider == "elevenlabs":
        return ELEVEN
    return {"voice": os.environ.get("TTS_VOICE", ""), "rate": os.environ.get("TTS_RATE", ""),
            "piper_model": os.environ.get("PIPER_MODEL", "") if provider == "piper" else ""}


def key_for(provider: str, text: str) -> str:
    blob = json.dumps({"p": provider, "s": _settings(provider), "t": text}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


# -- one clip -------------------------------------------------------------------------------------
def _elevenlabs(text: str, out: Path) -> None:
    key = os.environ["ELEVENLABS_API_KEY"]
    body = json.dumps({"text": text, "model_id": ELEVEN["model_id"],
                       "voice_settings": ELEVEN["voice_settings"]}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN['voice_id']}?output_format={ELEVEN['format']}",
        data=body, headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg",
                            "User-Agent": "demo-video-kit/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                out.write_bytes(r.read())
                return
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(4 * (attempt + 1))
                continue
            raise SystemExit(f"ElevenLabs refused the request ({e.code}): {detail}")
    raise SystemExit("ElevenLabs did not answer")


def _local(provider: str, text: str, out: Path) -> None:
    s = _settings(provider)
    if provider == "say":                                   # macOS
        cmd = ["say", "-o", str(out)] + (["-v", s["voice"]] if s["voice"] else []) + \
              (["-r", s["rate"]] if s["rate"] else []) + [text]
        subprocess.run(cmd, check=True, capture_output=True)
    elif provider == "espeak-ng":                           # Linux
        cmd = ["espeak-ng", "-w", str(out), "-s", s["rate"] or "160"] + (["-v", s["voice"]] if s["voice"] else [])
        subprocess.run(cmd + [text], check=True, capture_output=True)
    elif provider == "piper":
        subprocess.run(["piper", "--model", s["piper_model"], "--output_file", str(out)], input=text.encode(),
                       check=True, capture_output=True)
    elif provider == "sapi":                                # Windows
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.SetOutputToWaveFile('{out}'); $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text.encode(), check=True,
                       capture_output=True)
    else:
        raise SystemExit(f"unknown voice provider {provider!r}")


def to_wav(src: Path, wav: Path) -> None:
    """48 kHz mono, with leading and trailing silence trimmed, so every clip starts on its cue."""
    trim = ("silenceremove=start_periods=1:start_silence=0.05:start_threshold=-50dB,areverse,"
            "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-50dB,areverse")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", trim, "-ar", "48000", "-ac", "1",
                    str(wav)], check=True)


def seconds(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout.strip())


# -- all clips ------------------------------------------------------------------------------------
def make_clips(beats: list[dict], provider: str, cache: Path) -> tuple[dict, int]:
    """({beat id: {"wav", "seconds", "words", "wpm"}}, characters sent to a paid provider this run)."""
    cache.mkdir(parents=True, exist_ok=True)
    clips: dict = {}
    sent = 0
    for b in beats:
        words = len(b["spoken"].split())
        if provider == "none":
            clips[b["id"]] = {"wav": None, "seconds": round(words / WORDS_PER_SECOND_NO_VOICE, 2), "words": words,
                              "wpm": 0}
            continue
        k = key_for(provider, b["spoken"])
        ext = "mp3" if provider == "elevenlabs" else ("aiff" if provider == "say" else "wav")
        raw, wav = cache / f"{b['id']}-{k}.{ext}", cache / f"{b['id']}-{k}.48k.wav"
        if not raw.exists():
            if provider == "elevenlabs":
                _elevenlabs(b["spoken"], raw)
                sent += len(b["spoken"])
            else:
                _local(provider, b["spoken"], raw)
        if not wav.exists():
            to_wav(raw, wav)
        dur = seconds(wav)
        clips[b["id"]] = {"wav": str(wav), "seconds": round(dur, 2), "words": words,
                          "wpm": round(words / dur * 60) if dur else 0}
    return clips, sent
