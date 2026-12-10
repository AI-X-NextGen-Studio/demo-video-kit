"""From captured frames, cards and narration clips to one finished portrait MP4, plus captions and a transcript.

Steps:
1. `timeline()`  cards first, then every captured frame with the trimmed waits removed, then the closing
                 cards. Each frame is shown until the next one was drawn (ffmpeg concat demuxer with
                 per-frame durations), so the video plays at the speed the app really ran.
2. `check_timeline()`  no narration runs into the next beat, every caption is up long enough to read,
                 and the total length is inside the window you set.
3. `assemble()`  narration clips placed at each beat's start + LEAD, mixed without ducking, normalised to
                 -16 LUFS in two passes, faded at both ends (so a looping display does not click), then
                 H.264 yuv420p 30 fps with BT.709 tags, AAC, no metadata, fast start. With `subtitles`, the
                 subtitle bands from kit.subtitles are laid over every frame at the height you chose. With
                 `scale=2`, the file is 2160 x 3840 (4K portrait): frames are enlarged with Lanczos, bands are
                 drawn at that size.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .recorder import LEAD, MIN_BEAT, READ_S_PER_WORD, H, W, Recorder


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def card_seconds(caption: str, clip_seconds: float, extra: float = 1.2) -> float:
    return max(LEAD + 0.2 + clip_seconds + extra, READ_S_PER_WORD * len(caption.split()), MIN_BEAT)


def timeline(rec: Recorder, intro: list[str], outro: list[str], cards: dict[str, Path | list[Path]], beats: dict,
             clips: dict) -> tuple[list, list]:
    """([(image, seconds)], [placed beat]) for the whole video. `intro`/`outro` are card ids in order."""
    frames = rec.cast.wall_clock_frames()
    live_start = rec.marks[0]["start"]
    trims = sorted(rec.trims)

    def cut_before(t: float) -> float:
        return sum(max(0.0, min(b, t) - max(a, live_start)) for a, b in trims if a < t)

    def in_trim(t: float) -> bool:
        return any(a <= t < b for a, b in trims)

    def card(bid: str, at: float) -> tuple[dict, float]:
        s = card_seconds(beats[bid]["caption"], clips[bid]["seconds"])
        return ({"id": bid, "out": at, "caption": beats[bid]["caption"], "spoken": beats[bid]["spoken"],
                 "wav": clips[bid]["wav"], "clip": clips[bid]["seconds"]}, s)

    def card_items(bid: str, s: float) -> list:
        c = cards[bid]
        if isinstance(c, list):                    # an animated card: frames at 30 fps, then hold the last
            step = 1 / 30
            return [(f, step) for f in c[:-1]] + [(c[-1], max(step, s - step * (len(c) - 1)))]
        return [(c, s)]

    items, placed, at = [], [], 0.0
    for bid in intro:
        b, s = card(bid, at)
        placed.append(b)
        items += card_items(bid, s)
        at += s
    t_intro = at

    def out_t(t: float) -> float:
        return t_intro + (t - live_start) - cut_before(t)

    for m in rec.marks:
        placed.append({**{k: m[k] for k in ("id", "caption", "spoken", "wav", "clip")}, "out": out_t(m["start"])})
    live_len = out_t(rec.live_end) - t_intro
    first = [p for t, p in frames if t <= live_start]
    kept = [(live_start, first[-1] if first else frames[0][1])] + \
           [(t, p) for t, p in frames if live_start < t < rec.live_end and not in_trim(t)]
    for i, (t, p) in enumerate(kept):
        nxt = out_t(kept[i + 1][0]) if i + 1 < len(kept) else t_intro + live_len
        items.append((p, max(0.0, nxt - out_t(t))))
    at = t_intro + live_len
    for bid in outro:
        b, s = card(bid, at)
        placed.append(b)
        items += card_items(bid, s)
        at += s
    return items, placed


def check_timeline(placed: list, total: float, min_s: float, max_s: float) -> list[str]:
    problems = []
    for i, b in enumerate(placed):
        end = b["out"] + LEAD + b["clip"]
        nxt = placed[i + 1]["out"] if i + 1 < len(placed) else total
        if b["wav"] and end > nxt - 0.15:
            problems.append(f"narration of {b['id']} runs into the next beat ({end:.1f} > {nxt:.1f})")
        if nxt - b["out"] < READ_S_PER_WORD * len(b["caption"].split()):
            problems.append(f"caption of {b['id']} is not up long enough to read")
    if not min_s <= total <= max_s:
        problems.append(f"length {total:.0f} s is outside {min_s:.0f}-{max_s:.0f} s")
    return problems


# -- sound ----------------------------------------------------------------------------------------
def mix_audio(placed: list, total: float, out: Path) -> dict:
    """All clips on one track at their cue times, then two-pass loudnorm to -16 LUFS with 0.3 s fades.

    The true-peak target is -4.5 dB because AAC encoding can raise peaks: one of our cuts gained 2.1 dB (from -3.0 to
    -0.9). With this margin the finished MP4 should land at or below -1.5 dB; `loudness()` measures it."""
    voiced = [b for b in placed if b["wav"]]
    inputs, parts, labels = [], [], []
    for i, b in enumerate(voiced):
        inputs += ["-i", b["wav"]]
        parts.append(f"[{i}:a]adelay={int(round((b['out'] + LEAD) * 1000))}:all=1[a{i}]")
        labels.append(f"[a{i}]")
    graph = ";".join(parts) + ";" + "".join(labels) + \
        f"amix=inputs={len(voiced)}:normalize=0:dropout_transition=0,apad,atrim=0:{total:.3f}[m]"
    raw = out.with_name("narration-raw.wav")
    ff(*inputs, "-filter_complex", graph, "-map", "[m]", "-ar", "48000", "-ac", "2", str(raw))
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                            "loudnorm=I=-16:TP=-4.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    m = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    ln = (f"loudnorm=I=-16:TP=-4.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    ff("-i", str(raw), "-af", f"{ln},afade=t=in:d=0.3,afade=t=out:st={max(0, total - 0.3):.3f}:d=0.3",
       "-ar", "48000", "-ac", "2", str(out))
    return m


def assemble(items: list, placed: list, total: float, final: Path, subtitles: tuple[Path, int] | None = None,
             scale: int = 1) -> dict:
    """Write the MP4. Narration is mixed in when any beat has a clip.

    `subtitles` is (band list from kit.subtitles.band_list, top edge of the band in 1080 x 1920 pixels). `scale` 2
    makes a 2160 x 3840 file; render the bands with the same scale."""
    lst = final.with_name("frames.txt")
    with lst.open("w") as f:
        for p, s in items:
            if s > 0:
                f.write(f"file '{Path(p).resolve()}'\nduration {s:.4f}\n")
        f.write(f"file '{Path(items[-1][0]).resolve()}'\n")      # the concat demuxer ignores the last duration
    video = ["-f", "concat", "-safe", "0", "-i", str(lst)]
    tags = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    # Screenshots are full-range JPEGs: convert to TV range, or players show washed-out or crushed colour.
    vf = f"scale={W * scale}:{H * scale}:flags=lanczos:in_range=pc:out_range=tv,fps=30,format=yuv420p," + tags
    enc = ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-r", "30", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    tail = ["-t", f"{total:.3f}", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact",
            "-flags:a", "+bitexact", "-movflags", "+faststart", str(final)]     # no encoder or file-name tags
    info = {}
    audio_in, audio_out = [], ["-an"]
    if any(b["wav"] for b in placed):
        mixed = final.with_name("narration.wav")
        info["loudnorm_measured"] = mix_audio(placed, total, mixed)
        audio_in, audio_out = ["-i", str(mixed)], ["-map", "1:a", "-c:a", "aac", "-b:a", "160k"]
    if not subtitles:
        ff(*video, *audio_in, "-map", "0:v", *audio_out, "-vf", vf, *enc, *tail)
        return info
    bands, y = subtitles
    # The band pictures are RGB: lay them over in RGB, then convert once, so neither layer's colour shifts.
    graph = (f"[0:v]scale={W * scale}:{H * scale}:flags=lanczos,fps=30,format=gbrp[base];"
             f"[{1 + bool(audio_in)}:v]fps=30,format=gbrp[band];"
             f"[base][band]overlay=0:{y * scale}:eof_action=repeat:format=gbrp,"
             f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,{tags}[v]")
    ff(*video, *audio_in, "-f", "concat", "-safe", "0", "-i", str(bands), "-filter_complex", graph, "-map", "[v]",
       *audio_out, *enc, *tail)
    return info


# -- what goes beside the video -------------------------------------------------------------------
def write_texts(placed: list, total: float, folder: Path, title: str, note: str = "",
                subtitles: list | None = None) -> None:
    """captions.vtt (for players and accessibility) and transcript.md (caption + narration per beat).

    With `subtitles` (cues from kit.subtitles.cues_for), captions.vtt holds those instead: every spoken word."""
    def ts(s: float) -> str:
        return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:06.3f}"
    cues = ["WEBVTT", ""]
    lines = [f"# {title}: transcript", ""] + ([note, ""] if note else [])
    for i, b in enumerate(placed):
        end = placed[i + 1]["out"] if i + 1 < len(placed) else total
        cues += [f"{ts(b['out'])} --> {ts(end)}", b["caption"], ""]
        lines += [f"**{int(b['out'] // 60)}:{int(b['out'] % 60):02d} · {b['caption']}**  ", b["spoken"], ""]
    if subtitles:
        cues = ["WEBVTT", ""]
        for c in subtitles:
            cues += [f"{ts(c['start'])} --> {ts(c['end'])}", c["text"], ""]
    (folder / "captions.vtt").write_text("\n".join(cues))
    (folder / "transcript.md").write_text("\n".join(lines))


# -- checks on the finished file ------------------------------------------------------------------
def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:format_tags:stream=codec_name,width,height,r_frame_rate,codec_type,pix_fmt",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def loudness(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return {"integrated_lufs": float(i.group(1)) if i else None, "true_peak_dbfs": float(tp.group(1)) if tp else None}


def longest_freeze(path: Path, seconds: float = 12.0) -> float:
    """Longest stretch of identical frames longer than `seconds` (0 if none). Catches a stalled capture."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", f"freezedetect=n=-55dB:d={seconds}",
                        "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True)
    return max((float(x) for x in re.findall(r"freeze_duration: ([0-9.]+)", r.stderr)), default=0.0)


def stills(video: Path, placed: list, total: float, folder: Path) -> list[Path]:
    """One frame from the middle of each beat, plus a contact sheet. Look at every one before you ship."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    paths = []
    for i, b in enumerate(placed):
        end = placed[i + 1]["out"] if i + 1 < len(placed) else total
        t = b["out"] + min(1.5, (end - b["out"]) / 2)
        p = folder / f"{i:02d}.jpg"
        ff("-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(p))
        paths.append(p)
    cols = 5
    rows = (len(paths) + cols - 1) // cols
    ff("-i", str(folder / "%02d.jpg"), "-vf", f"scale=216:384,tile={cols}x{rows}:padding=6:color=white",
       "-frames:v", "1", "-q:v", "3", str(folder / "contact-sheet.jpg"))
    (folder / "index.json").write_text(json.dumps({f"{i:02d}.jpg": b["id"] for i, b in enumerate(placed)}, indent=1))
    return paths


def keep_awake() -> None:
    """A sleeping laptop stops the capture. On macOS, hold sleep off for as long as this process runs."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-d", "-i", "-m", "-s", "-u", "-w", str(os.getpid())])
