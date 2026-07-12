from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "showcase"
RESULT = OUT / "showcase_capture.json"


def free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_server(url: str) -> None:
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            if httpx.get(f"{url}/api/health", timeout=1).status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError("showcase server did not start")


def encode_frames(frame_dir: Path, frame_rate: float, mp4: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required to encode the showcase")

    common = [
        ffmpeg,
        "-y",
        "-framerate",
        f"{frame_rate:.6f}",
        "-i",
        str(frame_dir / "frame_%05d.jpg"),
    ]
    subprocess.run(
        common
        + [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frame_dir = OUT / "frames"
    if frame_dir.exists():
        shutil.rmtree(frame_dir)
    frame_dir.mkdir(parents=True)

    for stale in (
        OUT / "Human_Mode_v0_3_accelerated_showcase.mp4",
    ):
        stale.unlink(missing_ok=True)

    speed = max(0.05, float(os.getenv("SHOWCASE_SPEED", "0.18")))
    target_fps = max(2.0, float(os.getenv("SHOWCASE_CAPTURE_FPS", "6")))
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({"HOST": "127.0.0.1", "PORT": str(port), "PYTHONPATH": str(ROOT)})
    server = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    errors: list[str] = []
    result: dict[str, object] = {
        "status": "fail",
        "capture_method": "deterministic_browser_frames",
        "speed": speed,
        "nominal_duration_seconds": 90,
    }

    try:
        wait_for_server(base)
        executable = os.getenv("CHROMIUM_PATH")
        with sync_playwright() as pw:
            launch_options: dict[str, object] = {
                "headless": True,
                "args": ["--no-sandbox", "--disable-dev-shm-usage"],
            }
            if executable:
                launch_options["executable_path"] = executable
            browser = pw.chromium.launch(**launch_options)
            context = browser.new_context(
                viewport={"width": 1600, "height": 900},
                device_scale_factor=1,
            )
            page = context.new_page()
            page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
            page.on(
                "console",
                lambda msg: errors.append(f"console-error: {msg.text}")
                if msg.type == "error"
                else None,
            )
            page.goto(f"{base}/?autoplay=1&demoSpeed={speed}", wait_until="networkidle")
            director = page.locator("#demoDirector")
            director.wait_for(timeout=10_000)

            start = time.monotonic()
            frame_count = 0
            max_elapsed = max(45.0, 110.0 * speed)
            interval = 1.0 / target_fps

            while True:
                frame_started = time.monotonic()
                visible = director.is_visible()
                if not visible and frame_count > 0:
                    break
                page.screenshot(
                    path=str(frame_dir / f"frame_{frame_count:05d}.jpg"),
                    type="jpeg",
                    quality=86,
                    full_page=False,
                )
                frame_count += 1
                elapsed = time.monotonic() - start
                if elapsed > max_elapsed:
                    raise TimeoutError("Demo Director did not finish during capture")
                remaining = interval - (time.monotonic() - frame_started)
                if remaining > 0:
                    time.sleep(remaining)

            elapsed = time.monotonic() - start
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "showcase_final_frame.png"), full_page=False)
            page.close()
            context.close()
            browser.close()

        if errors:
            raise AssertionError(" | ".join(errors))
        if frame_count < 24:
            raise RuntimeError(f"Only {frame_count} showcase frames were captured")

        effective_fps = frame_count / elapsed
        mp4 = OUT / "Human_Mode_v0_3_accelerated_showcase.mp4"
        encode_frames(frame_dir, effective_fps, mp4)

        result.update(
            {
                "status": "pass",
                "browser_errors": errors,
                "frame_count": frame_count,
                "capture_elapsed_seconds": round(elapsed, 3),
                "encoded_frame_rate": round(effective_fps, 4),
                "target_capture_fps": target_fps,
                "mp4": str(mp4.relative_to(ROOT)),
                "accelerated_expected_seconds": round(90 * speed, 2),
                "final_view": "Platform",
            }
        )
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
