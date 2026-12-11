"""Title and closing cards: plain HTML pages, rendered at 1080 x 1920 and held on screen.

A card is any HTML you like. `card_page()` wraps your markup with the same caption band the live
beats use, so the video reads as one piece. Restyle freely: a card is the one place in the video you
fully control, so give it your project's own look rather than a template's.

Animated cards: give the page a `window.render = t => {...}` function that sets every element for time t
(seconds from the card's start), and use `render_animated()`. Each frame is captured at 30 fps after calling
render(t), so the motion is exact however slow the machine is, and it can land on a narrated word (find when a
word is said with `kit.checks.word_timings()`). Wrap the page's script in `(() => { ... })();`: pages are loaded
one after another into the same tab, and a second top-level `const` with the same name stops the script.

Fonts: the browser renders with the fonts installed on this machine. A misspelt font name falls back
silently, so look at the rendered card (`out/cards/*.jpg`) before you trust it.
"""
from __future__ import annotations

import base64
from pathlib import Path

from .recorder import H, W

BASE_CSS = """
*{box-sizing:border-box}html,body{margin:0;width:1080px;height:1920px;overflow:hidden}
body{background:#f4f6f7;color:#14232c;font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.card{position:absolute;left:90px;right:90px;top:120px;bottom:300px;display:flex;flex-direction:column;
  justify-content:center}
h1{font-size:112px;line-height:1.02;letter-spacing:-.02em;margin:0 0 28px}
.lede{font-size:46px;line-height:1.25;font-weight:500;margin:0 0 56px;max-width:860px}
.small{font-size:30px;line-height:1.5;color:#3f5561}
#__cap{position:absolute;left:0;right:0;bottom:0;background:rgba(14,28,38,.95);color:#fff;
  font:600 42px/1.24 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;padding:22px 46px 34px;
  border-top:5px solid #3fb6a8}
#__cap_t{font:700 19px/1 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;letter-spacing:.06em;
  color:#a6e3da;margin-bottom:12px}
"""


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card_page(inner_html: str, label: str, caption: str, css: str = "", clear_top: int = 0) -> str:
    """A full card page: your markup, then the caption band (label line + caption). `clear_top` moves the card's
    content down by that many pixels, to leave room for subtitles placed at the top, and hides the caption band: the
    subtitles carry every word, and a second line of text at the bottom only competes with them."""
    top = f".card{{top:{120 + clear_top}px}}#__cap{{display:none}}" if clear_top else ""
    return (f"<!doctype html><meta charset=utf-8><style>{BASE_CSS}{top}{css}</style><div class=card>{inner_html}</div>"
            f"<div id=__cap><div id=__cap_t>{esc(label)}</div><div id=__cap_s>{esc(caption)}</div></div>")


def render_cards(browser, pages: dict[str, str], folder: Path) -> dict[str, Path]:
    """Render each card's HTML to a JPEG at the video's size: {card id: image path}."""
    folder.mkdir(parents=True, exist_ok=True)
    ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
    page = ctx.new_page()
    out = {}
    for cid, html in pages.items():
        page.set_content(html)
        page.wait_for_timeout(250)                 # let fonts settle
        path = folder / f"{cid}.jpg"
        page.screenshot(path=str(path), type="jpeg", quality=95)
        out[cid] = path
    ctx.close()
    return out


FPS = 30


def render_animated(browser, pages: dict[str, str], folder: Path, seconds: dict[str, float],
                    backgrounds: dict[str, list[Path]] | None = None) -> dict[str, list[Path]]:
    """Capture animated cards frame by frame: {card id: [frame paths at 30 fps]}.

    Each page must define window.render(t). `seconds[cid]` is how long the animation runs; the timeline holds the
    last frame for the rest of the card's time on screen. `backgrounds[cid]` is a list of footage frames
    (kit.footage.frames): frame i goes into the page's <img id=bg> before render(t) is called."""
    folder.mkdir(parents=True, exist_ok=True)
    ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
    page = ctx.new_page()
    out = {}
    for cid, html in pages.items():
        page.goto("about:blank")
        page.set_content(html)
        page.evaluate("document.fonts.ready")
        frames = []
        bg = (backgrounds or {}).get(cid)
        for i in range(int(round(seconds[cid] * FPS)) + 1):
            if bg:
                data = base64.b64encode(bg[min(i, len(bg) - 1)].read_bytes()).decode()
                page.evaluate("async u => { const im = document.getElementById('bg');"
                              " if (!im) throw new Error('a card with footage needs <img id=bg>');"
                              " im.src = u; await im.decode(); }",
                              "data:image/jpeg;base64," + data)
            page.evaluate(f"render({i / FPS:.4f})")
            path = folder / f"{cid}-{i:04d}.jpg"
            page.screenshot(path=str(path), type="jpeg", quality=93)
            frames.append(path)
        out[cid] = frames
    ctx.close()
    return out
