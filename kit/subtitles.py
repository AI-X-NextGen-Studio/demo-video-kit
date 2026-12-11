"""Subtitles: every word the narrator says, in a band laid over the finished video.

Choosing where they go is one setting, `position`:

    "top"      the top 200 pixels (the sample's default: on a tall portrait display people read the top; the
               bottom is below eye level and hidden by anyone standing in front)
    "bottom"   the bottom 200 pixels (the same place as the recorder's caption band)
    "middle"   centred vertically
    840        any number: the band's top edge, in pixels of the 1080 x 1920 frame

The band is drawn as a picture per subtitle and laid over the video when it is encoded, so moving it between bottom,
middle and a number is a re-assembly, not a new recording. `examples/record_sample.py` shows the whole flow. With the
band at the top, the app is recorded starting below it (`Recorder(clear_top=clear_top(position))`) and the cards'
content moves down (`card_page(..., clear_top=...)`), so the band covers neither, and the caption band at the bottom
is hidden, so the subtitles are the only words on screen; at the bottom the band covers the caption band.

Timing comes from when each word is said in each narration clip (`kit.checks.word_timings`, faster-whisper). Without
faster-whisper the words are spread evenly over the clip, which is close but can run up to a second early or late.
The words shown are the script's `spoken` text; pass `written` pairs to show "15,464" where the voice was given
"fifteen thousand four hundred and sixty-four", or a product name as one word.
"""
from __future__ import annotations

import base64
import difflib
import hashlib
import re
from pathlib import Path

from .recorder import H, W

BAND_H, FPS = 200, 30
MAX_CHARS = {False: 78, True: 56}    # characters that fit two lines: without a logo, and with one beside the text
BREAK_BEFORE = {"and", "but", "or", "with", "from", "to", "before", "after", "that", "for", "in", "on", "because"}

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:200px;overflow:hidden;-webkit-font-smoothing:antialiased}
body{position:relative;background:var(--band);font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
body.edge-bottom{border-top:5px solid var(--accent)} body.edge-top{border-bottom:5px solid var(--accent)}
body.edge-none{border-top:5px solid var(--accent);border-bottom:5px solid var(--accent)}
.lbl{position:absolute;left:46px;top:22px;font-weight:700;font-size:19px;letter-spacing:.06em;color:var(--soft)}
.sub{position:absolute;left:46px;top:56px;font-weight:600;font-size:44px;line-height:1.16;color:var(--ink);
  text-wrap:balance}
.logo{position:absolute;right:40px;top:28px;height:138px}
"""
COLOURS = {"band": "rgba(14,28,38,.96)", "ink": "#fff", "accent": "#3fb6a8", "soft": "#a6e3da"}


def band_top(position: str | int) -> int:
    """The band's top edge in 1080 x 1920 pixels, from "bottom", "top", "middle" or a number."""
    if isinstance(position, int) or str(position).isdigit():
        y = int(position)
        if not 0 <= y <= H - BAND_H:
            raise ValueError(f"a subtitle band at {y} px would leave the frame (0 to {H - BAND_H})")
        return y
    places = {"bottom": H - BAND_H, "top": 0, "middle": (H - BAND_H) // 2}
    if position not in places:
        raise ValueError(f"subtitle position {position!r}: use bottom, top, middle or a number of pixels")
    return places[position]


def clear_top(position: str | int | None) -> int:
    """How many pixels the recorder and the cards keep free at the top: the band's height when it sits at the top."""
    return BAND_H if position not in (None, "none") and band_top(position) == 0 else 0


def edge_of(position: str | int) -> str:
    y = band_top(position)
    return "bottom" if y == H - BAND_H else "top" if y == 0 else "none"


def written_form(spoken: str, written: list[tuple[str, str]] | None = None) -> str:
    for a, b in written or []:
        spoken = spoken.replace(a, b)
    return spoken


def _n(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def chunks(text: str, limit: int = MAX_CHARS[False]) -> list[list[int]]:
    """Token ranges of `text.split()`: whole sentences where they fit; a longer one is cut at its most central comma,
    else before a joining word near its middle. A very short sentence joins the next; a short tail joins its sentence."""
    toks = text.split()
    sentences, cur = [], []
    for i, t in enumerate(toks):
        cur.append(i)
        if re.search(r"[.?!:]$", t):
            sentences.append(cur)
            cur = []
    if cur:
        sentences.append(cur)

    def length(ix: list[int]) -> int:
        return len(" ".join(toks[i] for i in ix))

    def split(ix: list[int]) -> list[list[int]]:
        if length(ix) <= limit or len(ix) < 2:
            return [ix]
        half = length(ix) / 2
        commas = [k for k in range(1, len(ix)) if toks[ix[k - 1]].endswith((",", ";"))]
        joins = [k for k in range(1, len(ix)) if toks[ix[k]].lower() in BREAK_BEFORE]
        for cands in (commas, joins, list(range(1, len(ix)))):
            good = [k for k in cands if length(ix[:k]) >= 12 and length(ix[k:]) >= 12]
            if good:
                k = min(good, key=lambda k: abs(length(ix[:k]) - half))
                return split(ix[:k]) + split(ix[k:])
        return [ix]

    out: list[list[int]] = []
    for sent in sentences:
        for n, piece in enumerate(split(sent)):
            whole_prev = out and re.search(r"[.?!:]$", toks[out[-1][-1]])
            if out and whole_prev and length(out[-1]) < 22 and length(out[-1] + piece) <= limit:
                out[-1] = out[-1] + piece
            elif out and n > 0 and length(piece) < 20 and length(out[-1] + piece) <= limit + 8:
                out[-1] = out[-1] + piece
            else:
                out.append(piece)
    return out


def token_times(text: str, heard: list | None, seconds: float) -> list[tuple[float, float]]:
    """Start and end of each shown word in its clip. `heard` is the clip's word timings; without them the words are
    spread over the clip by their length."""
    toks = text.split()
    if not heard:
        total = sum(len(t) + 1 for t in toks)
        out, at = [], 0.0
        for t in toks:
            d = seconds * (len(t) + 1) / total
            out.append((at, at + d))
            at += d
        return out
    a, b = [_n(t) for t in toks], [_n(w) for w, _, _ in heard]
    at: dict[int, int] = {}
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            at[blk.a + k] = blk.b + k
    times: list = [(heard[at[i]][1], heard[at[i]][2]) if i in at else None for i in range(len(toks))]
    first, last = heard[0][1], heard[-1][2]
    for i in range(len(toks)):
        if times[i] is None:
            lo = next((times[j][1] for j in range(i - 1, -1, -1) if times[j]), first)
            hi_j = next((j for j in range(i + 1, len(toks)) if times[j]), None)
            hi = times[hi_j][0] if hi_j is not None else last
            step = (hi - lo) / ((hi_j if hi_j is not None else len(toks)) - i + 1)
            times[i] = (lo + step, lo + step)
    return times


def cues_for(placed: list, total: float, lead: float, words: dict | None = None,
             written: list[tuple[str, str]] | None = None, logo: bool = False) -> list[dict]:
    """[{start, end, text}] for the whole video. `placed` comes from kit.assemble.timeline(); `words` maps each clip's
    wav path to its word timings (kit.checks.word_timings); `lead` is when narration starts after its beat; `logo`
    says whether the band carries a logo, which leaves less room for text."""
    cues, limit = [], MAX_CHARS[logo]
    voiced = [b for b in placed if b.get("wav")]
    for i, b in enumerate(voiced):
        text = written_form(b["spoken"], written)
        tt = token_times(text, (words or {}).get(b["wav"]), b["clip"])
        nxt = voiced[i + 1]["out"] + lead - 0.05 if i + 1 < len(voiced) else total
        parts = chunks(text, limit)
        toks = text.split()
        for k, ix in enumerate(parts):
            # A beat's first subtitle comes up with its narration: whisper often times a clip's first word late.
            start = b["out"] + lead - 0.1 if k == 0 else b["out"] + lead + tt[ix[0]][0] - 0.12
            end = (b["out"] + lead + tt[parts[k + 1][0]][0] - 0.12 if k + 1 < len(parts)
                   else min(b["out"] + lead + tt[ix[-1]][1] + 0.9, nxt))
            cues.append({"start": max(0.0, start), "end": end, "text": " ".join(toks[j] for j in ix)})
    for a, c in zip(cues, cues[1:]):
        a["end"] = min(a["end"], c["start"])
    return cues


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_bands(browser, cues: list, folder: Path, label: str, position: str | int = "bottom",
                 logo: Path | None = None, scale: int = 1, colours: dict | None = None) -> tuple[dict, list[str]]:
    """One PNG per subtitle, plus an empty band. Returns ({text: path}, [texts shrunk to fit two lines])."""
    folder.mkdir(parents=True, exist_ok=True)
    col = {**COLOURS, **(colours or {})}
    root = ":root{" + ";".join(f"--{k}:{v}" for k, v in col.items()) + "}"
    logo_html = ""
    if logo:
        kind = "png" if logo.suffix.lower() == ".png" else "jpeg" if logo.suffix.lower() in (".jpg", ".jpeg") else "svg+xml"
        logo_html = f'<img class=logo src="data:image/{kind};base64,{base64.b64encode(logo.read_bytes()).decode()}" alt="">'
    width = W - 46 - (40 + 246 + 30 if logo else 46)
    ctx = browser.new_context(viewport={"width": W, "height": BAND_H}, device_scale_factor=scale)
    page = ctx.new_page()
    made, crowded = {}, []
    for text in {c["text"] for c in cues} | {""}:
        key = hashlib.sha1(f"{position}|{scale}|{bool(logo)}|{text}".encode()).hexdigest()[:12]
        path = folder / f"band-{key}.png"
        page.set_content(f"<!doctype html><meta charset=utf-8><style>{root}{CSS}</style>"
                         f"<body class=edge-{edge_of(position)}><div class=lbl>{_esc(label)}</div>"
                         f"<div class=sub style='width:{width}px'>{_esc(text)}</div>{logo_html}")
        page.evaluate("document.fonts.ready")
        size = 44
        while page.evaluate("document.querySelector('.sub').getBoundingClientRect().height") > 44 * 1.16 * 2 + 2 \
                and size > 36:
            size -= 2
            page.evaluate(f"document.querySelector('.sub').style.fontSize='{size}px'")
        if size != 44:
            crowded.append(f"{text} ({size}px)")
        page.screenshot(path=str(path), type="png")
        made[text] = path
    ctx.close()
    return made, crowded


def band_list(cues: list, made: dict, total: float, out: Path) -> Path:
    """A concat list of band pictures covering the whole video, cut on whole frames (for kit.assemble)."""
    def fr(x: float) -> int:
        return int(round(x * FPS))
    spans, t = [], 0
    for c in cues:
        s, e = max(fr(c["start"]), t), fr(c["end"])
        if s > t:
            spans.append((t, s, ""))
        if e > s:
            spans.append((s, e, c["text"]))
            t = e
    if fr(total) > t:
        spans.append((t, fr(total), ""))
    lines = []
    for s, e, text in spans:
        lines += [f"file '{Path(made[text]).resolve()}'", f"duration {(e - s) / FPS:.6f}"]
    lines.append(f"file '{Path(made[spans[-1][2]]).resolve()}'")
    out.write_text("\n".join(lines) + "\n")
    return out

