"""Record a ~35 s portrait demo of the sample app: title card, four live beats, closing card.

    python examples/record_sample.py                  # narration from the best provider available
    python examples/record_sample.py --voice none     # captions only
    python examples/record_sample.py --voice say      # force macOS text-to-speech
    python examples/record_sample.py --check-voice    # also transcribe the narration and compare with the script
    python examples/record_sample.py --subtitles bottom  # subtitles elsewhere (top, bottom, middle, a pixel row, none)
    python examples/record_sample.py --scale 2        # 2160 x 3840 (4K portrait) instead of 1080 x 1920

Copy this file for your own project: change BEATS, the cards, and story(). Everything else stays.
Output: out/sample_demo.mp4, captions.vtt, transcript.md, summary.json, stills/ (look at them).

Subtitles show every narrated word in a band over the video. Where the band goes is the one setting SUBTITLES below
(or --subtitles). "top", the default, is where people read a tall portrait display: the app and the cards move down
to make room, and the caption band at the bottom is hidden. "bottom" covers the caption band instead. Timing comes from faster-whisper's word timings when it is installed (see WHISPER_PYTHON
in kit/checks.py); without it the words are spread evenly over each clip.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.assemble import (assemble, check_timeline, keep_awake, longest_freeze, loudness, probe,  # noqa: E402
                          stills, timeline, write_texts)
from kit.cards import card_page, esc, render_animated, render_cards                                            # noqa: E402
from kit.checks import check_narration, word_timings                                          # noqa: E402
from kit.recorder import LEAD, DemoFailure, Recorder                                          # noqa: E402
from kit.subtitles import band_list, band_top, clear_top, cues_for, render_bands              # noqa: E402
from kit.voice import make_clips, pick_provider                                               # noqa: E402

OUT = ROOT / "out"
PORT = 0                      # 0 = any free port; set one with --port if your app needs it
LABEL = "Sample app · nothing here is real"
TITLE = "Study Planner"
SUBTITLES = "top"             # where the subtitle band goes: "top", "bottom", "middle", a pixel row such as 840, or "none"
LOGO: Path | None = None      # an image shown at the right of the subtitle band (white on dark works best), or None

# The script. Caption: on screen, at most 14 words. Spoken: the caption's meaning, said the way a person
# would say it (numbers and acronyms spelt out). The video must make sense with the sound off.
BEATS = [
    {"id": "title", "caption": "A sample recording made with the demo-video kit.",
     "spoken": "This is a sample recording, made with the demo video kit."},
    {"id": "home", "caption": "One page shows your week.",
     "spoken": "The planner shows your whole week on one page."},
    {"id": "type", "caption": "Type what you want to study, in plain words.",
     "spoken": "You type what you want to study, in plain words."},
    {"id": "suggest", "caption": "The planner suggests a time. The slow part is cut.",
     "spoken": "The planner suggests a time. The wait is cut from the video, and marked on screen."},
    {"id": "accept", "caption": "You accept it, and it joins your week.",
     "spoken": "You stay in charge: accept it, and it joins your week."},
    {"id": "end", "caption": "Made with the demo-video kit.",
     "spoken": "Made with the demo video kit."},
]
BY_ID = {b["id"]: b for b in BEATS}
INTRO, OUTRO = ["title"], ["end"]


# The title card is animated: its page defines render(t), and render_animated() captures it frame by frame.
# The line writes itself in, then a bar draws under it. Time such moments to a narrated word if you like
# (kit.checks.word_timings gives when each word is said).
TITLE_JS = """<script>(() => {
  const lede = document.querySelector('.lede'), bar = document.querySelector('.bar');
  const words = lede.textContent.split(' ');
  const k = (t, a, d) => Math.min(1, Math.max(0, (t - a) / d));
  window.render = t => {
    const n = Math.round(words.length * k(t, 0.4, 2.0));
    lede.innerHTML = words.map((w, i) => i < n ? w : '<span style="opacity:0">' + w + '</span>').join(' ');
    bar.style.width = Math.round(860 * k(t, 2.6, 0.6)) + 'px';
  };
})();</script>"""
TITLE_CSS = ".bar{height:10px;width:0;background:#3fb6a8;border-radius:5px;margin:-28px 0 56px}"
TITLE_ANIMATION_S = 3.4


def cards_html(clear: int = 0) -> dict[str, str]:
    title = (f"<h1>{esc(TITLE)}</h1><p class=lede>A sample app, recorded end to end by a script.</p>"
             "<div class=bar></div><p class=small>Portrait 1080 × 1920 · captions on screen · narration optional</p>"
             + TITLE_JS)
    end = ("<h1>Made with<br>demo-video-kit</h1><p class=lede>Playwright drives the app. ffmpeg cuts the video. "
           "A voice reads the captions.</p><p class=small>Team: your names here</p>")
    return {"title": card_page(title, LABEL, BY_ID["title"]["caption"], TITLE_CSS, clear_top=clear),
            "end": card_page(end, LABEL, BY_ID["end"]["caption"], clear_top=clear)}


def story(rec: Recorder) -> dict:
    """The live part. Every beat checks what must be on screen, so a broken run fails instead of shipping."""
    facts = {}
    rec.beat("home", action=lambda: (rec.expect("Your week", "the week panel"), rec.highlight("#week", 2.0)))
    rec.beat("type", action=lambda: rec.type("#topic", "Statistics: hypothesis tests"))

    def suggest():
        rec.click("#suggest")
        with rec.trim():                                         # the 4 s "thinking" wait is cut
            facts["suggestion"] = rec.wait_text("#result", lambda t: t.startswith("Suggested"), "the suggestion", 20)
        rec.show("#result", 1.4)
    rec.beat("suggest", action=suggest)

    def accept():
        rec.click("#accept")
        rec.wait_text("#status", lambda t: t == "Added to your week.", "the confirmation", 5)
        rec.highlight("#added", 1.8)
    rec.beat("accept", action=accept)
    return facts


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def serve(folder: Path, port: int) -> http.server.ThreadingHTTPServer:
    """The sample app, on this machine only. For your project, start your own app instead."""
    handler = functools.partial(_Quiet, directory=str(folder))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="auto", help="auto, elevenlabs, say, espeak-ng, piper, sapi or none")
    ap.add_argument("--port", type=int, default=PORT, help="port for the sample app (0 = any free port)")
    ap.add_argument("--check-voice", action="store_true", help="transcribe the clips and compare with the script")
    ap.add_argument("--subtitles", default=SUBTITLES,
                    help="where the subtitle band goes: bottom, top, middle, a pixel row (0 to 1720), or none")
    ap.add_argument("--scale", type=int, default=1, choices=(1, 2), help="2 makes a 2160 x 3840 (4K portrait) file")
    ap.add_argument("--logo", type=Path, default=LOGO, help="an image for the right of the subtitle band")
    a = ap.parse_args()
    started = time.time()
    OUT.mkdir(exist_ok=True)

    provider = pick_provider(a.voice)
    sub_at = None if a.subtitles == "none" or provider == "none" else \
        (int(a.subtitles) if a.subtitles.isdigit() else a.subtitles)
    if sub_at is not None:
        band_top(sub_at)                                         # a wrong position stops here, before recording
    clips, sent = make_clips(BEATS, provider, OUT / "voice")
    print(f"narration: {provider}, {sum(c['seconds'] for c in clips.values()):.1f} s"
          + (f", {sent} characters sent" if sent else ""))

    keep_awake()
    httpd = serve(ROOT / "examples" / "sample_app", a.port)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pages = cards_html(clear_top(sub_at))
        cards = render_cards(browser, {"end": pages["end"]}, OUT / "cards")
        cards.update(render_animated(browser, {"title": pages["title"]}, OUT / "cards", {"title": TITLE_ANIMATION_S}))
        rec = Recorder(browser, base, BY_ID, clips, OUT, LABEL, clear_top=clear_top(sub_at))
        rec.start("/")
        try:
            facts = story(rec)
        finally:
            rec.stop()
            browser.close()
    httpd.shutdown()

    items, placed = timeline(rec, INTRO, OUTRO, cards, BY_ID, clips)
    total = sum(s for _, s in items)
    problems = check_timeline(placed, total, min_s=20, max_s=60)
    if problems:
        raise DemoFailure("timeline: " + "; ".join(problems))
    final = OUT / "sample_demo.mp4"
    subs, overlay = None, None
    if sub_at is not None:
        try:
            words = word_timings([c["wav"] for c in clips.values()])
        except SystemExit:
            words = None
            print("subtitles: faster-whisper not found, so words are spread evenly over each clip")
        subs = cues_for(placed, total, LEAD, words, logo=a.logo is not None)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            made, crowded = render_bands(browser, subs, OUT / "bands", LABEL, sub_at, a.logo, a.scale)
            browser.close()
        overlay = (band_list(subs, made, total, OUT / "bands.txt"), band_top(sub_at))
        facts["subtitles"] = {"position": sub_at, "band_top_px": band_top(sub_at), "chunks": len(subs),
                              "word_timings": words is not None, "shrunk_to_fit": crowded}
    facts.update(assemble(items, placed, total, final, subtitles=overlay, scale=a.scale))
    write_texts(placed, total, OUT, TITLE, subtitles=subs,
                note=f"Portrait {1080 * a.scale} x {1920 * a.scale}. Narration: {provider}.")
    info = probe(final)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    facts["video"] = {"seconds": round(float(info["format"]["duration"]), 1), "size": f"{v['width']}x{v['height']}",
                      "fps": v["r_frame_rate"], "pix_fmt": v.get("pix_fmt"),
                      "audio": any(s["codec_type"] == "audio" for s in info["streams"]),
                      "tags": info["format"].get("tags", {}), "longest_freeze_s": longest_freeze(final),
                      "mb": round(final.stat().st_size / 1048576, 1)}
    if facts["video"]["audio"]:
        facts["video"]["loudness"] = loudness(final)
    facts["beats"] = [{"id": b["id"], "at": round(b["out"], 2), "caption": b["caption"]} for b in placed]
    facts["trimmed_seconds"] = round(sum(b - a for a, b in rec.trims), 1)
    stills(final, placed, total, OUT / "stills")
    if a.check_voice and provider != "none":
        facts["voice_check"] = check_narration(BEATS, clips)
        for row in facts["voice_check"]:
            print(f"  {row['id']:<8} wer {row['wer']:.2f}{'  <-- read this line' if row['wer'] > 0.10 else ''}"
                  f"  | {row['heard']}")
    (OUT / "summary.json").write_text(json.dumps(facts, indent=1, default=str))
    print(f"wrote {final} ({facts['video']['seconds']} s, {facts['video']['size']}, {facts['video']['mb']} MB) "
          f"in {time.time() - started:.0f} s. Now look at out/stills/contact-sheet.jpg.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
