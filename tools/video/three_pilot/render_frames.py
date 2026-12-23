"""Render the Three.js pilot scene to a deterministic PNG sequence and MP4.

Usage (from the repository root):

    python tools/video/three_pilot/render_frames.py
    python tools/video/three_pilot/render_frames.py --episode m01-load-voltage-drop

The demo mode renders an 8 s silent clip.  Episode mode reads the existing
microcourse spec, lays out the measured narration timeline, renders one frame
per 1/30 s, concatenates the SAPI narration WAVs with their beat gaps, and
muxes the audio into the final MP4.

The scene loads a pinned Three.js module from unpkg.  Frames are produced by
calling ``window.renderFrame(i)`` in Chromium and screenshotting the page, so
the result does not depend on wall-clock animation or requestAnimationFrame.
Chrome is used through Playwright's ``channel="chrome"``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
SCENE = Path(__file__).with_name("scene.html")
DEFAULT_OUT = ROOT / "media" / "video" / "out" / "three-pilot.mp4"
VIDEO_TOOLS = ROOT / "tools" / "video"
sys.path.insert(0, str(VIDEO_TOOLS))


def _narration(timeline: dict, out: Path, engine: str = "edge") -> Path:
    import numpy as np

    import assemble
    import bgm
    import common

    sr = common.SAMPLE_RATE
    chunks = []
    for beat in timeline["beats"]:
        key = common.voice_cache_key(beat["vo"], beat["voice"], beat["rate"], engine)
        src = common.TTS / f"{key}.wav"
        if not src.is_file():
            raise SystemExit(f"missing narration for {beat['id']}: run narrate.py first ({src})")
        with wave.open(str(src), "rb") as r:
            if r.getnchannels() != 1 or r.getsampwidth() != 2 or r.getframerate() != sr:
                raise SystemExit(f"unexpected narration format in {src}")
            pcm = np.frombuffer(r.readframes(r.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        chunks.append(pcm)
        chunks.append(np.zeros(int(round((beat["gap"] + beat["hold"]) * sr))))
    voice = np.concatenate(chunks)
    n = voice.shape[0]

    gain, _, _ = assemble.rms_target_gain(voice)
    voice *= gain
    bgm_bus, _ = assemble.build_bgm(timeline, n)
    env = bgm.envelope_at(bgm.vo_envelope(voice), n)
    sfx_bus, _ = assemble.build_sfx(timeline, n)
    mix = voice + bgm.duck(bgm_bus, env) + sfx_bus
    peak = float(np.max(np.abs(mix)))
    if peak > assemble.CEILING:
        mix *= assemble.CEILING / peak

    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.clip(np.round(mix * 32767), -32768, 32767).astype("<i2").tobytes())
    return out


VIEWPORTS = {"landscape": (1280, 720), "portrait": (1080, 1920)}


def render(frames_dir: Path, fps: int, seconds: float, timeline: dict | None,
           fmt: str = "landscape", max_frames: int | None = None) -> int:
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.png"):
        old.unlink()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        vw, vh = VIEWPORTS[fmt]
        page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
        page.goto(SCENE.as_uri())
        page.wait_for_function("window.__ready === true", timeout=60_000)
        page.evaluate("(f) => window.setFormat(f)", fmt)
        if timeline is not None:
            page.evaluate("(tl) => window.setEpisode(tl)", timeline)
            expected = int(page.evaluate("window.TOTAL_FRAMES"))
        else:
            expected = int(round(fps * seconds))
            total = int(page.evaluate("window.TOTAL_FRAMES"))
            if expected > total:
                raise SystemExit(f"{seconds}s at {fps} fps needs {expected} frames, scene has {total}")
        if max_frames is not None:
            expected = min(expected, max_frames)
        for i in range(expected):
            page.evaluate("(i) => window.renderFrame(i)", i)
            page.screenshot(path=str(frames_dir / f"frame_{i:04d}.png"))
            if i and i % 300 == 0:
                print(f"  {i}/{expected} frames", flush=True)
        browser.close()
    return expected


def assemble(frames_dir: Path, out: Path, fps: int, audio: Path | None) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    video = out.with_name(out.stem + ".video.mp4") if audio else out
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-movflags", "+faststart", str(video),
    ], check=True)
    if audio:
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video), "-i", str(audio),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            "-shortest", "-movflags", "+faststart", str(out),
        ], check=True)
        video.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--frames-dir", type=Path, default=None)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--seconds", type=float, default=8.0)
    ap.add_argument("--episode", default=None, help="microcourse slug, e.g. m01-load-voltage-drop")
    ap.add_argument("--format", choices=sorted(VIEWPORTS), default="landscape")
    ap.add_argument("--max-frames", type=int, default=None)
    ap.add_argument("--keep-frames", action="store_true")
    args = ap.parse_args(argv)

    if args.out is None:
        if args.episode:
            suffix = "-3d-portrait.mp4" if args.format == "portrait" else "-3d.mp4"
            args.out = ROOT / "media" / "video" / "out" / f"{args.episode}{suffix}"
        else:
            args.out = DEFAULT_OUT

    timeline = None
    if args.episode:
        import spec

        timeline = spec.timeline(args.episode)
        args.fps = int(timeline.get("fps", args.fps))

    tmp = None
    if args.frames_dir is None:
        tmp = Path(tempfile.mkdtemp(prefix="three-pilot-", dir=ROOT / "media" / "video" / "work"))
        frames_dir = tmp / "frames"
    else:
        frames_dir = args.frames_dir
    try:
        total = render(frames_dir, args.fps, args.seconds, timeline, args.format, args.max_frames)
        audio = None
        if timeline is not None:
            work = (tmp or frames_dir.parent) / "episode"
            work.mkdir(parents=True, exist_ok=True)
            (work / f"{timeline['slug']}-timeline.json").write_text(
                json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            meta_path = ROOT / "media" / "video" / "work" / "episodes" / timeline["slug"] / "narrate.json"
            engine = "edge"
            if meta_path.is_file():
                engine = json.loads(meta_path.read_text(encoding="utf-8")).get("engine", engine)
            audio = _narration(timeline, work / f"{timeline['slug']}-narration.wav", engine)
        assemble(frames_dir, args.out, args.fps, audio)
        print(f"rendered {total} frames ({total / args.fps:.1f} s) -> {args.out}")
    finally:
        if tmp is not None and not args.keep_frames:
            shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
