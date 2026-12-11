"""Drive the app in a real browser and capture every frame it draws, in portrait.

How it works:
- The browser window is 1080 x 1920 and the page is zoomed (default 1.5), so the app lays itself out
  about 720 px wide and every frame is already at the video's size. (A 720 x 1280 window at 1.5x pixel
  density looks the same, but the browser's screencast then hands back 720 x 1280 frames.)
- Frames come straight from Chrome's own screencast (CDP `Page.startScreencast`), each with the time it
  was drawn, so a long wait can later be cut out of the timeline.
- Each `beat()` sets a caption, runs the actions, and then holds the screen until the narration for that
  beat has finished (narration is made first, so its length is known).
- `trim()` marks a wait the viewer does not need to sit through. It is cut from the video and a
  "Wait shortened" badge shows just after the cut.
- `expect()` and `wait_text()` fail the run when the screen is not what the script says it is. A broken
  run stops; it never ships with a caption that does not match the picture.

Always wait with `page.wait_for_timeout`, never `time.sleep`: the screencast's frames arrive only while
Playwright is waiting on the browser.
"""
from __future__ import annotations

import base64
import json
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from .overlay import OVERLAY_JS, STYLE_JS

W, H = 1080, 1920
LEAD, TAIL = 0.3, 0.6              # narration starts LEAD after its caption; the beat holds TAIL after it ends
READ_S_PER_WORD, MIN_BEAT = 0.4, 4.0
MAX_CAPTION_WORDS = 14


class DemoFailure(Exception):
    """The screen was not what the script expected. Fix the script or the app, then record again."""


class Screencast:
    """Frames straight from the browser, each with the time it was drawn."""

    def __init__(self, ctx, page, folder: Path, quality: int = 92):
        self.cdp = ctx.new_cdp_session(page)
        self.folder, self.quality = folder, quality
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        self.frames: list[tuple[float, Path]] = []
        self.offsets: list[float] = []
        self.cdp.on("Page.screencastFrame", self._on)

    def _on(self, ev) -> None:
        now = time.time()
        ts = ev.get("metadata", {}).get("timestamp")
        if ts:
            self.offsets.append(now - ts)
        path = self.folder / f"{len(self.frames):06d}.jpg"
        path.write_bytes(base64.b64decode(ev["data"]))
        self.frames.append((ts if ts else now, path))
        self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

    def start(self) -> None:
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": self.quality, "maxWidth": W,
                                                "maxHeight": H, "everyNthFrame": 1})

    def stop(self) -> None:
        self.cdp.send("Page.stopScreencast")

    def wall_clock_frames(self) -> list[tuple[float, Path]]:
        """Frame times moved from the browser's clock to this machine's clock."""
        offset = sorted(self.offsets)[len(self.offsets) // 2] if self.offsets else 0.0
        return sorted((t + offset, p) for t, p in self.frames)


class Recorder:
    """One recording session. `beats` maps a beat id to {"caption", "spoken"}; `clips` comes from kit.voice."""

    def __init__(self, browser, base_url: str, beats: dict, clips: dict, out: Path, label: str,
                 zoom: float = 1.5, extra_css: str = "", timeout_ms: int = 120_000, clear_top: int = 0):
        """`clear_top`: pixels at the top of the frame the app keeps free (for subtitles placed at the top; see
        kit.subtitles.clear_top). The page starts below that strip; a header the app pins to the top stays under it.
        The caption band at the bottom is then hidden, so the subtitles are the only words on screen."""
        self.base, self.beats, self.clips, self.out, self.label = base_url.rstrip("/"), beats, clips, out, label
        self.ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
        top = (f"html{{padding-top:{clear_top}px !important}}#__cap{{display:none !important}}" if clear_top
               else "")
        self.ctx.add_init_script(STYLE_JS % json.dumps(f"body{{zoom:{zoom}}}" + top + extra_css))
        self.ctx.add_init_script(OVERLAY_JS)
        self.ctx.set_default_timeout(timeout_ms)
        self.page = self.ctx.new_page()
        self.marks: list[dict] = []
        self.trims: list[tuple[float, float]] = []
        self.shots = out / "shots"
        shutil.rmtree(self.shots, ignore_errors=True)
        self.shots.mkdir(parents=True)
        self.cast: Screencast | None = None
        self.live_end = 0.0
        self.t0, self.m0 = time.time(), time.monotonic()

    # -- start and stop --------------------------------------------------------------------------
    def start(self, path: str = "/") -> None:
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("load")
        self.cast = Screencast(self.ctx, self.page, self.out / "frames")
        self.cast.start()
        self.page.wait_for_timeout(600)

    def stop(self) -> None:
        self.live_end = time.time() + 0.2
        self.page.wait_for_timeout(500)
        if self.cast:
            self.cast.stop()
        self.ctx.close()

    # -- one captioned, narrated beat ------------------------------------------------------------
    def beat(self, bid: str, action=None, goto: str | None = None, fill: dict | None = None,
             shot: bool = True) -> dict:
        """Show the caption, go to the page, run the action, then hold until the narration is done."""
        b = self.beats[bid]
        caption = b["caption"].format(**(fill or {}))
        words = len(caption.split())
        if words > MAX_CAPTION_WORDS:
            raise DemoFailure(f"caption for {bid} has {words} words; keep it to {MAX_CAPTION_WORDS}")
        clip = self.clips[bid]["seconds"]
        need = max(LEAD + clip + TAIL, READ_S_PER_WORD * words, MIN_BEAT)
        self.page.evaluate("([t, s]) => window.__demo.caption(t, s)", [self.label, caption])
        start = time.time()
        mark = {"id": bid, "start": start, "caption": caption, "spoken": b["spoken"], "clip": clip,
                "wav": self.clips[bid].get("wav")}
        self.marks.append(mark)
        if goto:
            self.goto(goto)
        if action:
            action()
        kept = (time.time() - start) - self.trimmed_since(start)
        if kept < need:
            self.page.wait_for_timeout(int((need - kept) * 1000))
        self.check_awake()
        mark["kept"] = round((time.time() - start) - self.trimmed_since(start), 2)
        if shot:
            self.page.screenshot(path=str(self.shots / f"{len(self.marks):02d}-{bid}.jpg"), type="jpeg", quality=85)
        return mark

    def trimmed_since(self, t: float) -> float:
        return sum(max(0.0, b - max(a, t)) for a, b in self.trims if b > t)

    @contextmanager
    def trim(self, badge: str = "Wait shortened"):
        """A wait the viewer does not need to sit through: cut from the video, marked just after the cut."""
        a = time.time()
        yield
        b = time.time()
        if b - a > 1.0:
            self.trims.append((a + 0.4, b))          # keep the first 0.4 s so the click is seen to happen
            self.page.evaluate("(t) => window.__demo.badge(t, true)", badge)
            self.page.wait_for_timeout(1300)
            self.page.evaluate("() => window.__demo.badge('', false)")

    def check_awake(self) -> None:
        """Uptime stops while the machine sleeps and wall clock does not. A gap between them means lost time."""
        lost = (time.time() - self.t0) - (time.monotonic() - self.m0)
        if lost > 4.0:
            raise DemoFailure(f"the machine slept for about {lost:.0f} s mid-recording; record again")

    # -- page actions ----------------------------------------------------------------------------
    def goto(self, path: str) -> None:
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("load")
        self.page.wait_for_timeout(600)

    def expect(self, text: str, what: str) -> None:
        """Fail the run unless `text` is on the page."""
        if self.page.get_by_text(text).count() == 0:
            raise DemoFailure(f"expected to see '{text}' ({what}) on {self.page.url}")

    def _centre(self, sel: str):
        loc = self.page.locator(sel).first
        if loc.count() == 0:
            raise DemoFailure(f"nothing matches {sel!r} on {self.page.url}")
        loc.evaluate("e => e.scrollIntoView({block: 'center', inline: 'nearest'})")
        self.page.wait_for_timeout(200)
        box = loc.bounding_box()
        if box is None:
            raise DemoFailure(f"{sel!r} is not visible on {self.page.url}")
        return loc, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def _move(self, sel: str, pause_ms: int):
        loc, x, y = self._centre(sel)
        self.page.evaluate("([x, y]) => window.__demo.cursor(x, y)", [x, y])
        self.page.wait_for_timeout(pause_ms)
        return loc

    def type(self, sel: str, text: str, delay_ms: int = 14) -> None:
        """Move the cursor to a field and type into it, a little faster than a person."""
        loc = self._move(sel, 420)
        loc.fill("")
        loc.type(text, delay=delay_ms)
        self.page.wait_for_timeout(120)

    def choose(self, sel: str, value: str) -> None:
        loc = self._move(sel, 180)
        loc.select_option(value)
        self.page.wait_for_timeout(60)

    def click(self, sel: str, navigates: bool = False, trimmed: bool = False, timeout_ms: int = 120_000) -> None:
        """Move the cursor, press, click. `navigates=True` waits for the next page; `trimmed=True` cuts that wait."""
        loc = self._move(sel, 450)
        self.page.evaluate("() => window.__demo.press(true)")
        self.page.wait_for_timeout(120)
        if navigates:
            def go():
                with self.page.expect_navigation(timeout=timeout_ms):
                    loc.click()
                self.page.wait_for_load_state("load")
            if trimmed:
                with self.trim():
                    go()
            else:
                go()
        else:
            loc.click()
        self.page.evaluate("() => window.__demo.press(false)")
        self.page.wait_for_timeout(350)
        self.check_awake()

    def highlight(self, sel: str, seconds: float = 1.6) -> None:
        """Outline whatever a Playwright selector finds, for `seconds`."""
        loc = self.page.locator(sel)
        if loc.count() == 0:
            raise DemoFailure(f"nothing to highlight: {sel!r} on {self.page.url}")
        loc.evaluate_all("els => els.forEach(e => e.classList.add('__hl'))")
        self.page.wait_for_timeout(int(seconds * 1000))
        loc.evaluate_all("els => els.forEach(e => e.classList.remove('__hl'))")

    def show(self, sel: str, seconds: float = 2.0, block: str = "center") -> None:
        """Scroll an element into view, smoothly, and outline it."""
        loc = self.page.locator(sel).first
        if loc.count() == 0:
            raise DemoFailure(f"nothing matches {sel!r} on {self.page.url}")
        loc.evaluate("(e, b) => e.scrollIntoView({block: b, inline: 'nearest', behavior: 'smooth'})", block)
        self.page.wait_for_timeout(900)
        self.highlight(sel, seconds)

    def text_of(self, sel: str) -> str:
        loc = self.page.locator(sel).first
        return (loc.inner_text() if loc.count() else "").strip()

    def wait_text(self, sel: str, pred, what: str, timeout: float = 60.0) -> str:
        """Wait until the element's text passes `pred`; fail the run if it never does."""
        end = time.time() + timeout
        while time.time() < end:
            t = self.text_of(sel)
            if pred(t):
                return t
            self.page.wait_for_timeout(150)
        raise DemoFailure(f"timed out waiting for {what}: last saw {self.text_of(sel)!r}")
