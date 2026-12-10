"""Generated footage behind a card: a short clip from a video model on Replicate, cut into frames at the video's size.

    from kit.footage import generate, frames
    generate("kwaivgi/kling-v3-omni-video",
             {"prompt": PROMPT, "mode": "pro", "duration": 10, "aspect_ratio": "9:16", "generate_audio": False},
             OUT / "footage.mp4")
    bg = frames(OUT / "footage.mp4", OUT / "footage", slow=1.15)
    cards = render_animated(browser, {"end": html}, OUT / "cards", {"end": len(bg) / 30}, backgrounds={"end": bg})

The card's page needs `<img id=bg>` filling the frame (and usually a dark gradient over it so text stays readable);
render_animated() puts frame i of the footage in it before calling render(t). The CareSignals video closes this way:
ten seconds of an older adult's hands picking up a phone that has just lit up, played 15 % slower, a line of text
fading in over it, then the footage blurred and darkened behind the credits.

Lessons from making it:
- Replicate's API sits behind Cloudflare, which refused requests with a default client signature ("The site owner has
  blocked access based on your browser's signature"). Sending your own User-Agent header fixed it; this module does.
- Each generation is paid and takes minutes (about 2 minutes of compute for 10 s of Kling v3 Omni, pro mode). Make
  two from different prompts and choose by looking at frames from each, not just the first one.
- Write the prompt with no names of people, projects, sponsors or places: it is sent to an outside service. Describe
  the scene. Ask for no text and no logos (generated lettering is gibberish), keep faces out of frame, and turn any
  screen away from the camera.
- Say on screen or in the credits that the footage is generated and shows no real person.

The token is read from the REPLICATE_API_TOKEN environment variable. Never print it or commit it.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from .recorder import H, W

API = "https://api.replicate.com/v1"
USER_AGENT = "demo-video-kit/1.0"           # any name of your own; the default client signature is refused


def _headers() -> dict:
    token = os.environ.get("REPLICATE_API_TOKEN")
    if not token:
        raise SystemExit("set REPLICATE_API_TOKEN (from replicate.com, Account settings, API tokens)")
    return {"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT, "Content-Type": "application/json"}


def _call(url: str, data: dict | None = None) -> dict:
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=_headers(), method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def model_info(model: str) -> dict:
    """The model's description and latest version. Free: use it to check the token and the header before paying."""
    m = _call(f"{API}/models/{model}")
    return {"name": f"{m['owner']}/{m['name']}", "description": m.get("description"),
            "latest_version": (m.get("latest_version") or {}).get("id")}


def generate(model: str, inputs: dict, out: Path, poll_s: float = 10.0) -> dict:
    """Run one prediction (paid), wait for it, save the video to `out`. Returns the prediction's id and timings."""
    p = _call(f"{API}/models/{model}/predictions", {"input": inputs})
    started = time.time()
    while p["status"] not in ("succeeded", "failed", "canceled"):
        time.sleep(poll_s)
        p = _call(p["urls"]["get"])
    if p["status"] != "succeeded":
        raise SystemExit(f"generation {p['status']}: {p.get('error')}")
    url = p["output"] if isinstance(p["output"], str) else p["output"][0]
    out.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=300) as r:
        out.write_bytes(r.read())
    return {"id": p["id"], "model": model, "waited_s": round(time.time() - started),
            "predict_time_s": (p.get("metrics") or {}).get("predict_time")}


def frames(video: Path, folder: Path, slow: float = 1.0) -> list[Path]:
    """The clip as 1080 x 1920 JPEG frames at 30 fps, filling the frame (cropped, never stretched). `slow` 1.15 plays
    it 15 % slower, which suits a closing shot."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    vf = (f"setpts={slow}*PTS,fps=30,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:"
          f"in_color_matrix=bt709:in_range=tv,crop={W}:{H},format=rgb24")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf", vf, "-an", "-q:v", "2",
                    str(folder / "%04d.jpg")], check=True)
    return sorted(folder.glob("*.jpg"))
