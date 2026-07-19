from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx
from PIL import Image
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "showcase"
RELEASE_DATE = "2026-07-19"
VIEWPORT = {"width": 1920, "height": 1080}
RESULT = OUT / f"{RELEASE_DATE}_showcase_capture.json"
PRIVACY_STYLE = """
input, textarea, select {
  color: transparent !important;
  caret-color: transparent !important;
  text-shadow: none !important;
}
input[type='checkbox'], input[type='radio'] {
  appearance: none !important;
  background: #f1efe8 !important;
  border: 1px solid #bcb7ad !important;
}
"""
SCENES = (
    ("problem", "Many websites are hard to follow."),
    ("clearer_view", "Same task. Clearer steps."),
    ("clearstep", "One clear decision. One matching page item."),
    ("same_task", "The clearer view cannot change what the website asks."),
    ("local_help_preview", "One question. No message delivered."),
    ("final_review_preview", "See the plan. Nothing is sent."),
    ("trust", "See what is needed and what can be skipped."),
    ("optional_stays_optional", "Optional stays optional."),
    ("planned_result", "Review the plan before you finish the demo."),
    ("task_details", "Every step links back to the original."),
    ("made_up_website_report", "See the kind of report a website team could use."),
    ("human_mode", "Same task. A view that works better for you."),
)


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
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError("showcase server did not start within 20 seconds")


def stop_server(server: subprocess.Popen[bytes]) -> None:
    if server.poll() is not None:
        return
    server.terminate()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=5)


def git_revision() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    revision = completed.stdout.strip()
    return revision if completed.returncode == 0 and revision else "unavailable"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def chromium_path(playwright: Any) -> str | None:
    configured = os.getenv("CHROMIUM_PATH")
    candidates = [
        Path(configured) if configured else None,
        Path(playwright.chromium.executable_path),
        Path(os.getenv("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.getenv("ProgramFiles(x86)", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.getenv("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.getenv("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for candidate in candidates:
        if candidate is not None and candidate.is_file():
            return str(candidate)
    cache = Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright"
    installed = sorted(cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
    return str(installed[0]) if installed else None


def working_tree_dirty() -> bool:
    unstaged = subprocess.run(
        ["git", "diff", "--quiet"], cwd=ROOT, check=False
    ).returncode
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=ROOT, check=False
    ).returncode
    return unstaged != 0 or staged != 0


def capture_source_record() -> dict[str, Any]:
    source_paths = (
        ROOT / "app.py",
        ROOT / "static" / "index.html",
        ROOT / "static" / "app.js",
        ROOT / "static" / "styles.css",
        Path(__file__).resolve(),
    )
    files = {
        str(path.relative_to(ROOT)).replace("\\", "/"): sha256_file(path)
        for path in source_paths
    }
    combined = hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {
        "git_revision": git_revision(),
        "working_tree_dirty": working_tree_dirty(),
        "capture_source_sha256": combined,
        "files": files,
    }


def add_privacy_style(page: Page) -> None:
    for frame in page.frames:
        try:
            frame.add_style_tag(content=PRIVACY_STYLE)
        except Exception:
            continue


def capture_scene(page: Page, index: int, slug: str, caption: str) -> dict[str, Any]:
    expected_scene = f"{index:02d} / {len(SCENES):02d}"
    page.locator("#directorScene").wait_for()
    page.wait_for_function(
        "expected => document.querySelector('#directorScene')?.textContent?.trim() === expected",
        arg=expected_scene,
    )
    page.locator("#stageCaptionTitle").filter(has_text=caption).wait_for()
    page.wait_for_timeout(850)
    add_privacy_style(page)
    path = OUT / f"{RELEASE_DATE}_scene_{index:02d}_{slug}.png"
    page.screenshot(path=str(path), full_page=False)
    with Image.open(path) as image:
        width, height = image.size
        normalized = image.convert("RGB")
    if (width, height) != (VIEWPORT["width"], VIEWPORT["height"]):
        raise AssertionError(f"unexpected scene dimensions for {path.name}: {(width, height)}")
    # Drop browser-specific PNG chunks and encode the pixels deterministically.
    # This prevents arbitrary compressed bytes from looking like private path
    # text to the fail-closed publication scanner.
    normalized.save(path, format="PNG", optimize=True)
    return {
        "scene": index,
        "caption": caption,
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "width": width,
        "height": height,
        "sha256": sha256_file(path),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ffmpeg_available = shutil.which("ffmpeg") is not None
    ffprobe_available = shutil.which("ffprobe") is not None
    result: dict[str, Any] = {
        "schema_version": 1,
        "release": "Human Mode v0.4 Build Week release candidate",
        "release_date": RELEASE_DATE,
        "capture_date": RELEASE_DATE,
        "status": "capture_failed",
        "capture_method": "deterministic_captioned_storyboard",
        "source": capture_source_record(),
        "viewport": VIEWPORT,
        "primary_tour": {
            "nominal_duration_seconds": 90,
            "scene_count": len(SCENES),
            "includes_trust": True,
            "activates_picturepath": False,
            "picturepath_scene_count": 0,
        },
        "privacy": {
            "scope": "controlled synthetic demo only",
            "live_websites_captured": False,
            "browser_profile_captured": False,
            "real_form_values_visible": False,
            "synthetic_demo_values_may_be_visible": True,
            "query_parameters_recorded": False,
        },
        "audio": {
            "status": "operator_pending",
            "captured": False,
            "complete_narration_reviewed": False,
            "note": (
                "Storyboard capture is silent. The operator must record and audibly "
                "review every complete sentence."
            ),
        },
        "video": {
            "status": "operator_pending",
            "captured": False,
            "ffmpeg_available": ffmpeg_available,
            "ffprobe_available": ffprobe_available,
            "note": (
                "No MP4 is created here. A public video under three minutes with "
                "complete narration remains an operator task."
            ),
        },
        "final_submission_video_ready": False,
        "scenes": [],
    }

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
    failure: BaseException | None = None
    browser_errors: list[str] = []

    try:
        wait_for_server(base)
        with sync_playwright() as playwright:
            launch_options: dict[str, object] = {
                "headless": True,
                "args": ["--no-sandbox", "--disable-dev-shm-usage"],
            }
            executable = chromium_path(playwright)
            if executable:
                launch_options["executable_path"] = executable
            browser = playwright.chromium.launch(**launch_options)
            context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
            page = context.new_page()
            page.on("pageerror", lambda exc: browser_errors.append(f"pageerror: {exc}"))
            page.on(
                "console",
                lambda message: browser_errors.append(f"console-error: {message.text}")
                if message.type == "error"
                else None,
            )
            page.goto(base, wait_until="networkidle")
            page.get_by_text("Demo ready", exact=True).wait_for()
            if page.evaluate("window.HumanModeDemo.scenes") != len(SCENES):
                raise AssertionError("showcase scene count no longer matches the release storyboard")
            if page.evaluate("window.HumanModeDemo.duration") != 90:
                raise AssertionError("showcase duration is no longer 90 seconds")

            page.locator("#showcaseButton").click()
            page.locator("#demoDirector").wait_for()
            if page.locator("#directorMute").is_enabled():
                page.locator("#directorMute").click()
            page.locator("#directorPause").click()
            page.wait_for_function(
                "() => document.querySelector('#directorPause')?.getAttribute('aria-label') === 'Resume demo'"
            )

            scenes: list[dict[str, Any]] = []
            for index, (slug, caption) in enumerate(SCENES, start=1):
                if index > 1:
                    page.evaluate("window.HumanModeDemo.next()")
                scenes.append(capture_scene(page, index, slug, caption))

            page.evaluate("window.HumanModeDemo.stop(true)")
            page.locator("#demoDirector").wait_for(state="hidden")
            page.close()
            context.close()
            browser.close()

        if browser_errors:
            raise AssertionError(" | ".join(browser_errors))

        result["scenes"] = scenes
        result["status"] = "storyboard_complete"
    except BaseException as exc:
        failure = exc
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        stop_server(server)
        RESULT.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    print(json.dumps(result, indent=2, sort_keys=True))
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
