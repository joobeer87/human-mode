from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence"
RELEASE_DATE = "2026-07-19"
VIEWPORT = {"width": 1920, "height": 1080}
SHEET_SIZE = (1800, 1200)
MANIFEST = OUT / f"{RELEASE_DATE}_build_week_asset_manifest.json"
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
    raise RuntimeError("preview server did not start within 20 seconds")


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


def working_tree_dirty() -> bool:
    unstaged = subprocess.run(
        ["git", "diff", "--quiet"], cwd=ROOT, check=False
    ).returncode
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=ROOT, check=False
    ).returncode
    return unstaged != 0 or staged != 0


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
            # A frame may detach while a view changes. The local demo is the only
            # capture target, so retrying on the next still is sufficient.
            continue


def clean(page: Page) -> None:
    page.evaluate(
        "document.querySelectorAll('.toast').forEach(node => node.remove()); "
        "window.scrollTo(0, 0)"
    )
    add_privacy_style(page)


def screenshot(page: Page, name: str) -> Path:
    path = OUT / name
    clean(page)
    page.screenshot(path=str(path), full_page=False)
    with Image.open(path) as image:
        if image.size != (VIEWPORT["width"], VIEWPORT["height"]):
            raise AssertionError(f"unexpected still dimensions for {name}: {image.size}")
        normalized = image.convert("RGB")
    # Drop browser-specific PNG chunks and encode the pixels deterministically.
    # This also prevents arbitrary compressed bytes from looking like private
    # path text to the fail-closed publication scanner.
    normalized.save(path, format="PNG", optimize=True)
    return path


def font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    candidates: list[Path] = []
    windows_directory = os.getenv("WINDIR")
    if windows_directory:
        candidates.append(
            Path(windows_directory) / "Fonts" / ("arialbd.ttf" if bold else "arial.ttf")
        )
    candidates.append(
        Path(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        )
    )
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def fit_image(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as source:
        image = source.convert("RGB")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    return image


def make_contact_sheet(
    stills: list[tuple[str, Path]], target: Path
) -> None:
    width, height = SHEET_SIZE
    canvas = Image.new("RGB", SHEET_SIZE, "#f3f0e8")
    draw = ImageDraw.Draw(canvas)
    draw.text((54, 34), "HUMAN MODE · v0.4", font=font(44, bold=True), fill="#171713")
    draw.text(
        (54, 88),
        "Controlled demo · same task, clearer views · no real sending or buying",
        font=font(23),
        fill="#5f5e57",
    )
    gap = 28
    top = 142
    cell_w = (width - 3 * gap) // 2
    cell_h = (height - top - 3 * gap) // 2
    label_h = 42

    for index, (label, path) in enumerate(stills[:4]):
        column = index % 2
        row = index // 2
        cell_x = gap + column * (cell_w + gap)
        cell_y = top + gap + row * (cell_h + gap)
        draw.rounded_rectangle(
            (cell_x, cell_y, cell_x + cell_w, cell_y + cell_h),
            radius=18,
            fill="#fffdf9",
            outline="#c5bfb3",
            width=2,
        )
        image = fit_image(path, (cell_w - 22, cell_h - label_h - 20))
        image_x = cell_x + (cell_w - image.width) // 2
        image_y = cell_y + 10
        canvas.paste(image, (image_x, image_y))
        draw.text(
            (cell_x + 18, cell_y + cell_h - label_h + 3),
            label,
            font=font(24, bold=True),
            fill="#292820",
        )

    canvas.save(target)


def make_thumbnail(source: Path, target: Path) -> None:
    canvas = Image.new("RGB", SHEET_SIZE, "#f3f0e8")
    draw = ImageDraw.Draw(canvas)
    draw.text((66, 40), "HUMAN MODE", font=font(62, bold=True), fill="#171713")
    draw.text(
        (66, 111),
        "Same task. A clearer view.",
        font=font(38),
        fill="#4d3be5",
    )
    draw.text(
        (66, 165),
        "Controlled local demo · live pilot stays read-only",
        font=font(23),
        fill="#5f5e57",
    )
    image = fit_image(source, (1668, 938))
    x = (SHEET_SIZE[0] - image.width) // 2
    y = 232 + (938 - image.height) // 2
    draw.rounded_rectangle(
        (x - 8, y - 8, x + image.width + 8, y + image.height + 8),
        radius=18,
        fill="#fffdf9",
        outline="#bdb7ac",
        width=3,
    )
    canvas.paste(image, (x, y))
    canvas.save(target)


def image_record(path: Path, *, label: str, role: str) -> dict[str, Any]:
    with Image.open(path) as image:
        width, height = image.size
    return {
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "label": label,
        "role": role,
        "width": width,
        "height": height,
        "sha256": sha256_file(path),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "schema_version": 1,
        "release": "Human Mode v0.4 Build Week release candidate",
        "release_date": RELEASE_DATE,
        "capture_date": RELEASE_DATE,
        "status": "capture_failed",
        "source": capture_source_record(),
        "privacy": {
            "scope": "controlled synthetic demo only",
            "live_websites_captured": False,
            "browser_profile_captured": False,
            "real_form_values_visible": False,
            "synthetic_demo_values_may_be_visible": True,
            "query_parameters_recorded": False,
        },
        "primary_demo": {
            "modes": ["ClearStep", "Trust"],
            "activates_picturepath": False,
            "picturepath_scene_count": 0,
        },
        "picturepath": {
            "status": "optional_concept_only",
            "child_testing_complete": False,
        },
        "audio": {
            "status": "operator_pending",
            "captured": False,
            "note": "These are silent stills. Complete narration must be reviewed by the operator.",
        },
        "video": {
            "status": "operator_pending",
            "captured": False,
            "note": "The final narrated submission video is not produced by this still-capture tool.",
        },
        "assets": [],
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
    assets: list[tuple[Path, str, str]] = []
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

            easier = screenshot(page, f"{RELEASE_DATE}_build_week_easier_view.png")
            assets.append((easier, "Easier view before activation", "supporting_still"))

            page.locator("#activateButton").click()
            page.locator('[data-testid="compile-theatre"]').wait_for()
            preparing = screenshot(page, f"{RELEASE_DATE}_build_week_preparing_clearstep.png")
            assets.append((preparing, "Preparing ClearStep", "supporting_still"))
            page.locator('[data-testid="experience-shell"][data-mode="clearstep"]').wait_for()
            page.wait_for_timeout(800)
            clearstep = screenshot(page, f"{RELEASE_DATE}_build_week_clearstep.png")
            assets.append((clearstep, "ClearStep", "primary_still"))

            page.locator('[data-mode="trust"]').click()
            page.locator('[data-testid="experience-shell"][data-mode="trust"]').wait_for()
            page.wait_for_function("() => !document.body.classList.contains('is-mode-switching')")
            page.wait_for_timeout(300)
            trust = screenshot(page, f"{RELEASE_DATE}_build_week_trust.png")
            assets.append((trust, "Trust", "primary_still"))

            page.locator('[data-view="graph"]').click()
            page.locator(".graph-lanes").wait_for()
            task_details = screenshot(page, f"{RELEASE_DATE}_build_week_task_details.png")
            assets.append((task_details, "Task details", "primary_still"))

            page.locator('[data-view="studio"]').click()
            page.locator(".studio-grid").wait_for()
            studio = screenshot(page, f"{RELEASE_DATE}_build_week_for_websites.png")
            assets.append((studio, "Made-up example for websites", "primary_still"))

            page.locator('[data-view="about"]').click()
            page.locator(".platform-hero").wait_for()
            about = screenshot(page, f"{RELEASE_DATE}_build_week_about.png")
            assets.append((about, "About Human Mode", "supporting_still"))
            page.locator("#extensionSetupButton").click()
            page.locator("#extensionSetupDialog").wait_for()
            extension_setup = screenshot(
                page, f"{RELEASE_DATE}_build_week_extension_setup.png"
            )
            assets.append(
                (extension_setup, "Read-only extension setup", "secondary_pilot_still")
            )

            page.goto(base, wait_until="networkidle")
            page.get_by_text("Demo ready", exact=True).wait_for()
            page.locator("#showcaseButton").click()
            page.locator("#demoDirector").wait_for()
            if page.locator("#directorMute").is_enabled():
                page.locator("#directorMute").click()
            page.locator("#directorPause").click()
            page.wait_for_timeout(450)
            director = screenshot(page, f"{RELEASE_DATE}_build_week_demo_director.png")
            assets.append((director, "Guided demo director", "supporting_still"))

            page.locator("#directorClose").click()
            page.goto(base, wait_until="networkidle")
            page.get_by_text("Demo ready", exact=True).wait_for()
            page.locator('.scenario-button[data-scenario="toy"]').click()
            page.locator("#activateButton").click()
            page.locator("#picturePathSetupDialog").wait_for()
            picturepath = screenshot(
                page, f"{RELEASE_DATE}_build_week_picturepath_concept_optional.png"
            )
            assets.append(
                (picturepath, "PicturePath optional concept", "optional_concept_still")
            )

            page.close()
            context.close()
            browser.close()

        if browser_errors:
            raise AssertionError(" | ".join(browser_errors))

        thumbnail = OUT / f"{RELEASE_DATE}_build_week_thumbnail.png"
        make_thumbnail(clearstep, thumbnail)
        assets.append((thumbnail, "Build Week thumbnail", "submission_thumbnail"))

        contact_sheet = OUT / f"{RELEASE_DATE}_build_week_contact_sheet.png"
        make_contact_sheet(
            [
                ("ClearStep", clearstep),
                ("Trust", trust),
                ("Task details", task_details),
                ("Made-up website report", studio),
            ],
            contact_sheet,
        )
        assets.append((contact_sheet, "Release contact sheet", "review_contact_sheet"))

        result["assets"] = [
            image_record(path, label=label, role=role) for path, label, role in assets
        ]
        result["status"] = "stills_complete"
        result["final_submission_video_ready"] = False
    except BaseException as exc:
        failure = exc
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["assets"] = [
            image_record(path, label=label, role=role)
            for path, label, role in assets
            if path.exists()
        ]
    finally:
        stop_server(server)
        MANIFEST.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    print(json.dumps(result, indent=2, sort_keys=True))
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
