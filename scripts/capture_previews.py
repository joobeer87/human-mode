from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence"


def free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait(url: str) -> None:
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            if httpx.get(f"{url}/api/health", timeout=1).status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError("preview server did not start")


def clean(page: Page) -> None:
    page.evaluate("document.querySelectorAll('.toast').forEach(node => node.remove()); window.scrollTo(0, 0)")


def screenshot(page: Page, name: str) -> Path:
    path = OUT / name
    clean(page)
    page.screenshot(path=str(path), full_page=False)
    return path


def make_contact_sheet(paths: list[Path], target: Path) -> None:
    width, height = 1920, 1080
    canvas = Image.new("RGB", (width, height), "#f3f0e8")
    draw = ImageDraw.Draw(canvas)
    draw.text((58, 30), "HUMAN MODE / MEAT MODE — v0.3", fill="#171713")
    draw.text((58, 60), "Task compilation · source evidence · guided demo · website flywheel", fill="#66665f")
    gap, top = 24, 105
    cell_w = (width - 3 * gap) // 2
    cell_h = (height - top - 3 * gap) // 2
    for index, path in enumerate(paths[:4]):
        image = Image.open(path).convert("RGB")
        image.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        x = gap + (index % 2) * (cell_w + gap) + (cell_w - image.width) // 2
        y = top + gap + (index // 2) * (cell_h + gap) + (cell_h - image.height) // 2
        canvas.paste(image, (x, y))
        draw.rounded_rectangle((gap + (index % 2) * (cell_w + gap), top + gap + (index // 2) * (cell_h + gap), gap + (index % 2) * (cell_w + gap) + cell_w, top + gap + (index // 2) * (cell_h + gap) + cell_h), radius=14, outline="#c5bfb3", width=2)
    canvas.save(target)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({"HOST": "127.0.0.1", "PORT": str(port), "PYTHONPATH": str(ROOT)})
    server = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        wait(base)
        executable = os.getenv("CHROMIUM_PATH")
        with sync_playwright() as pw:
            launch_options: dict[str, object] = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if executable:
                launch_options["executable_path"] = executable
            browser = pw.chromium.launch(**launch_options)
            context = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)

            original = context.new_page()
            original.goto(base, wait_until="networkidle")
            original_path = screenshot(original, "release_preview_original.png")

            original.locator("#activateButton").click()
            original.locator('[data-testid="compile-theatre"]').wait_for()
            compile_path = screenshot(original, "release_preview_compiler.png")
            original.locator('[data-testid="experience-shell"]').wait_for()
            original.wait_for_timeout(1300)
            original.locator("#stepInput").fill("0482917356")
            clear_path = screenshot(original, "release_preview_clearstep.png")
            original.close()

            picture = context.new_page()
            picture.goto(base, wait_until="networkidle")
            picture.locator('[data-scenario="toy"]').click()
            picture.locator("#activateButton").click()
            picture.locator('[data-testid="experience-shell"]').wait_for()
            picture.wait_for_timeout(1300)
            picture.locator('[data-choice-id="space"]').click()
            picture.locator("#nextStepButton").click()
            picture.locator('[data-product-id="moon_rocket"]').click()
            picture.wait_for_timeout(250)
            picture_path = screenshot(picture, "release_preview_picturepath.png")
            picture.close()

            director = context.new_page()
            director.goto(base, wait_until="networkidle")
            director.locator("#showcaseButton").click()
            director.locator("#demoDirector").wait_for()
            director.locator("#directorPause").click()
            director.wait_for_timeout(350)
            director_path = screenshot(director, "release_preview_demo_director.png")
            director.close()

            context.close()
            browser.close()

        shutil.copy2(director_path, OUT / "release_preview.png")
        make_contact_sheet([original_path, compile_path, clear_path, picture_path], OUT / "release_preview_contact_sheet.png")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    main()
