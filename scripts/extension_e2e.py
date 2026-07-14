from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from ctypes import wintypes
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen

import httpx
from PIL import Image, ImageGrab
from playwright.sync_api import BrowserContext, Page, Worker, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "browser_extension"
EVIDENCE = ROOT / "evidence" / "extension_e2e.json"
SCREENSHOTS = ROOT / "evidence" / "screenshots"
PORT = int(os.getenv("HM_EXTENSION_E2E_PORT", "8041"))
UPSTREAM_PORT = int(os.getenv("HM_EXTENSION_E2E_UPSTREAM_PORT", str(PORT + 1)))
BACKEND = f"http://127.0.0.1:{PORT}"
UPSTREAM = f"http://127.0.0.1:{UPSTREAM_PORT}"
SOURCE_HOST = "northstar.test"
SOURCE_ORIGIN = f"http://{SOURCE_HOST}:{PORT}"
SOURCE_PATTERN = f"{SOURCE_ORIGIN}/*"
SOURCE_URL = f"{SOURCE_ORIGIN}/demo/live?private=must-disappear#private-document"
MANUAL_TIMEOUT_SECONDS = int(os.getenv("HM_EXTENSION_E2E_MANUAL_TIMEOUT", "300"))
CANARIES = (
    "A value that must never leave the page",
    "private@example.invalid",
    "555-0101",
    "never-capture-this",
    "synthetic-secret-token",
    "must-disappear",
    "private-document",
)
ADVERSARIAL_CANARIES = (
    "OUTSIDE_SCOPE_CANARY",
    "SHADOW_VALUE_CANARY",
    "HIDDEN_TYPE_CANARY",
    "DISPLAY_NONE_CANARY",
    "VISIBILITY_HIDDEN_CANARY",
    "OPACITY_ZERO_CANARY",
    "ZERO_SIZE_CANARY",
    "RADIO_VALUE_CANARY",
    "RADIO_CHECKED_CANARY",
)
ALL_CANARIES = CANARIES + ADVERSARIAL_CANARIES
BROWSER_ERROR_CATEGORIES = ("context_console", "context_page", "worker_console", "source_page")
FORBIDDEN_CAPTURE_KEYS = {"value", "checked", "files", "form_data", "cookies", "local_storage", "session_storage"}
SAFE_HIGHLIGHT_IDS = {"saveProgress", "sendApplication"}
MAX_PROXY_BODY_BYTES = 1_000_000
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


class CompileRecorder:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.recorded = threading.Event()
        self.privacy: dict[str, Any] | None = None
        self.compile: dict[str, Any] | None = None
        self.error: str | None = None

    def fail(self, error: object) -> None:
        with self.lock:
            self.error = f"compile_validation_{type(error).__name__}"
        self.recorded.set()

    def record(self, payload: object, response_payload: object) -> bool:
        try:
            if not isinstance(payload, dict):
                raise AssertionError("The compile request payload was not a JSON object.")
            if not isinstance(response_payload, dict):
                raise AssertionError("The compile response payload was not a JSON object.")
            privacy = validate_payload(payload)
            compile_evidence = validate_result_payload(response_payload)
            with self.lock:
                self.privacy = privacy
                self.compile = compile_evidence
            return True
        except Exception as exc:
            self.fail(exc)
            return False
        finally:
            self.recorded.set()


def recording_proxy(recorder: CompileRecorder, upstream: str = UPSTREAM) -> type[BaseHTTPRequestHandler]:
    class RecordingProxyHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self._forward()

        def do_POST(self) -> None:  # noqa: N802
            self._forward()

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._forward()

        def log_message(self, _format: str, *_args: object) -> None:
            return

        def _forward(self) -> None:
            if self.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length > MAX_PROXY_BODY_BYTES:
                recorder.fail("The local recording proxy rejected an oversized request.")
                self.send_error(413, "Request too large")
                return
            body = self.rfile.read(length) if length else b""
            forwarded_headers = {
                key: value
                for key, value in self.headers.items()
                if key.lower() not in HOP_BY_HOP_HEADERS | {"content-length", "host"}
            }
            compile_exchange = self.command == "POST" and self.path == "/api/live/compile"
            try:
                response = httpx.request(
                    self.command,
                    f"{upstream}{self.path}",
                    headers=forwarded_headers,
                    content=body,
                    timeout=30,
                )
                if compile_exchange:
                    try:
                        request_payload = json.loads(body)
                        response_payload = response.json()
                        if not recorder.record(request_payload, response_payload):
                            self.send_error(502, "Compile exchange rejected")
                            return
                    except Exception as exc:
                        recorder.fail(f"The compile exchange was not valid JSON: {exc}")
                        self.send_error(502, "Compile exchange rejected")
                        return
                    finally:
                        request_payload = None
                        response_payload = None
                        body = b""
            except Exception as exc:
                recorder.fail(f"The local recording proxy could not forward the request: {exc}")
                self.send_error(502, "Local upstream unavailable")
                return
            self.send_response(response.status_code)
            for key, value in response.headers.items():
                if key.lower() not in HOP_BY_HOP_HEADERS | {"content-encoding", "content-length"}:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(response.content)))
            self.end_headers()
            self.wfile.write(response.content)
            self.wfile.flush()
            if compile_exchange:
                mark_forwarded = getattr(recorder, "mark_forwarded", None)
                if callable(mark_forwarded):
                    mark_forwarded()

    return RecordingProxyHandler


def safe_text(value: object, limit: int = 500) -> str:
    text = str(value).replace(str(ROOT), "<repo>")

    def strip_url(match: re.Match[str]) -> str:
        raw = match.group(0)
        try:
            parsed = urlsplit(raw)
            return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
        except ValueError:
            return "<url>"

    text = re.sub(r"https?://[^\s'\"<>]+", strip_url, text)
    for canary in ALL_CANARIES:
        text = text.replace(canary, "<redacted-canary>")
    return text[:limit]


def record_browser_error(counts: dict[str, int], category: str) -> None:
    counts[category] += 1


def assert_adversarial_canaries_absent(report: dict[str, Any], screenshots: list[Path]) -> None:
    serialized = json.dumps(report, ensure_ascii=False, sort_keys=True)
    for canary in ADVERSARIAL_CANARIES:
        if canary in serialized:
            raise AssertionError("HM-042 canary entered extension evidence.")
        encoded = canary.encode("utf-8")
        if any(encoded in path.read_bytes() for path in screenshots if path.is_file()):
            raise AssertionError("HM-042 canary entered extension screenshot evidence.")


def wait_for(predicate: Callable[[], bool], timeout: int, message: str, page: Page) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        page.wait_for_timeout(250)
    raise TimeoutError(message)


def wait_for_server(process: subprocess.Popen[bytes], base_url: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("The local Human Mode service exited before the extension test began.")
        try:
            with urlopen(f"{base_url}/api/health", timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise TimeoutError("The local Human Mode service did not become ready.")


def all_keys(value: object) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            keys.add(str(key))
            keys.update(all_keys(child))
    elif isinstance(value, list):
        for child in value:
            keys.update(all_keys(child))
    return keys


def extension_worker(context: BrowserContext) -> Worker:
    workers = [worker for worker in context.service_workers if worker.url.startswith("chrome-extension://")]
    if not workers:
        worker = context.wait_for_event("serviceworker", timeout=20_000)
        if worker.url.startswith("chrome-extension://"):
            workers.append(worker)
    if len(workers) != 1:
        raise AssertionError(f"Expected one MV3 service worker, found {len(workers)}.")
    return workers[0]


def bundled_chromium(playwright: Any) -> str:
    configured = os.getenv("CHROMIUM_PATH")
    if configured and Path(configured).is_file():
        return configured
    expected = Path(playwright.chromium.executable_path)
    if expected.is_file():
        return str(expected)
    cache = Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright"
    installed = sorted(cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
    if installed:
        return str(installed[0])
    raise RuntimeError("A full Playwright Chromium build is required for the unpacked-extension test.")


def chromium_window() -> int | None:
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    matches: list[int] = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    @callback_type
    def visit(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        if "Community Recreation Access Pass" in title.value and (
            "Chromium" in title.value or "Chrome for Testing" in title.value
        ):
            matches.append(int(hwnd))
        return True

    user32.EnumWindows(visit, 0)
    return matches[0] if len(matches) == 1 else None


def capture_sidepanel_crop(path: Path) -> bool:
    hwnd = chromium_window()
    if hwnd is None:
        return False
    user32 = ctypes.windll.user32
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False
    # Keep only the installed side-panel content. Browser chrome and the source page
    # stay outside this evidence crop, so visible source values are never retained.
    image = ImageGrab.grab(
        bbox=(rect.right - 350, rect.top + 88, rect.right, rect.bottom),
        all_screens=True,
    )
    image.save(path)
    return True


def check_existing_evidence() -> None:
    report = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    if report.get("task") != "HM-041" or report.get("status") != "pass" or report.get("errors") != []:
        raise AssertionError("HM-041 extension evidence is not a clean pass.")
    privacy = report.get("privacy", {})
    expected_privacy = {
        "all_canaries_absent": True,
        "canaries_checked": len(CANARIES),
        "compile_request_observed": True,
        "forbidden_capture_keys_absent": True,
        "query_and_fragment_absent": True,
        "values_transmitted": False,
        "hidden_controls_omitted": 1,
        "password_controls_sensitive_omitted": 1,
    }
    if any(privacy.get(key) != value for key, value in expected_privacy.items()):
        raise AssertionError("HM-041 privacy evidence is incomplete.")
    compile_evidence = report.get("compile", {})
    if compile_evidence.get("page_checks_passed") != 7 or compile_evidence.get("page_checks_total") != 7:
        raise AssertionError("HM-041 did not retain seven passing checks.")
    if compile_evidence.get("all_action_id_null") is not True or compile_evidence.get("all_metadata_read_only") is not True:
        raise AssertionError("HM-041 authority evidence is incomplete.")
    permission = report.get("permission", {})
    if permission.get("before_user_action") is not False or permission.get("after_user_action") is not True:
        raise AssertionError("HM-041 permission evidence is incomplete.")
    if permission.get("granted_nonlocal_origins") != [SOURCE_PATTERN] or permission.get("only_active_origin_added") is not True:
        raise AssertionError("HM-041 granted more than the mapped active origin.")
    highlight_evidence = report.get("highlight", {})
    if highlight_evidence.get("source_selector") not in {f"#{value}" for value in SAFE_HIGHLIGHT_IDS}:
        raise AssertionError("HM-041 retained an unsafe highlight target.")
    if any(highlight_evidence.get(key) is not True for key in ("extension_owned_style", "visible_outline", "user_removed")):
        raise AssertionError("HM-041 reversible highlight evidence is incomplete.")
    screenshot_privacy = report.get("screenshot_privacy", {})
    if screenshot_privacy != {"privacy_safe_crop": True, "raw_page_values_not_retained": True}:
        raise AssertionError("HM-041 screenshot privacy evidence is incomplete.")
    expected_screenshots = [
        SCREENSHOTS / "11_extension_source_highlight.png",
        SCREENSHOTS / "12_extension_installed_sidepanel.png",
    ]
    if report.get("screenshots") != [str(path.relative_to(ROOT)).replace("\\", "/") for path in expected_screenshots]:
        raise AssertionError("HM-041 screenshot paths are incomplete.")
    if not all(path.is_file() for path in expected_screenshots):
        raise AssertionError("HM-041 privacy-safe local screenshots are missing.")
    assert_adversarial_canaries_absent(report, expected_screenshots)
    with Image.open(expected_screenshots[0]) as source_image, Image.open(expected_screenshots[1]) as panel_image:
        if source_image.width > 250 or source_image.height > 100:
            raise AssertionError("The source evidence is not restricted to the highlighted element.")
        if panel_image.width > 350:
            raise AssertionError("The installed-extension evidence is not restricted to the side panel.")
    print("PASS: HM-041 evidence is a privacy-safe true-extension pass with least-privilege authority")


def validate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    all_canaries_absent = all(canary not in serialized for canary in ALL_CANARIES)
    if not all_canaries_absent:
        raise AssertionError("A source-page privacy canary entered the compile request.")
    captured_keys = all_keys(payload)
    forbidden = sorted(captured_keys & FORBIDDEN_CAPTURE_KEYS)
    if forbidden:
        raise AssertionError(f"Forbidden source capture keys were present: {forbidden}")
    page = payload.get("page", {})
    if page.get("url") != f"{SOURCE_ORIGIN}/demo/live":
        raise AssertionError(f"Unexpected sanitized source URL: {page.get('url')!r}")
    if page.get("origin") != SOURCE_ORIGIN:
        raise AssertionError(f"Unexpected source origin: {page.get('origin')!r}")
    privacy = page.get("privacy", {})
    if privacy.get("values_transmitted") is not False:
        raise AssertionError("The request did not assert zero value transmission.")
    if privacy.get("query_parameters_removed") is not True or privacy.get("fragment_removed") is not True:
        raise AssertionError("Query and fragment removal was not asserted.")
    if privacy.get("hidden_controls_omitted") != 1 or privacy.get("password_controls_omitted") != 1:
        raise AssertionError("Hidden/password control evidence was not preserved.")
    password_controls = [element for element in page.get("elements", []) if element.get("input_type") == "password"]
    if len(password_controls) != 1 or password_controls[0].get("value_state") != "sensitive-omitted":
        raise AssertionError("The password control was not represented as sensitive-omitted.")
    return {
        "compile_request_observed": True,
        "canaries_checked": len(CANARIES),
        "adversarial_canaries_checked": len(ADVERSARIAL_CANARIES),
        "all_canaries_absent": all_canaries_absent,
        "forbidden_capture_keys_absent": True,
        "query_and_fragment_absent": True,
        "values_transmitted": False,
        "hidden_controls_omitted": 1,
        "password_controls_sensitive_omitted": 1,
    }


def validate_result_payload(result: dict[str, Any]) -> dict[str, Any]:
    serialized = json.dumps(result, ensure_ascii=False, sort_keys=True)
    if any(canary in serialized for canary in ALL_CANARIES):
        raise AssertionError("A source-page privacy canary entered the compile response.")
    checks = result.get("verification", {}).get("checks", [])
    passed = sum(1 for check in checks if check.get("passed") is True)
    steps = result.get("steps", [])
    all_action_null = bool(steps) and all(step.get("action_id") is None for step in steps)
    all_read_only = bool(steps) and all(step.get("metadata", {}).get("read_only") is True for step in steps)
    if len(checks) != 7 or passed != 7:
        raise AssertionError(f"Expected seven passing page checks, got {passed}/{len(checks)}.")
    if not all_action_null or not all_read_only:
        raise AssertionError("A live step gained action authority.")
    return {
        "page_checks_passed": passed,
        "page_checks_total": len(checks),
        "step_count": len(steps),
        "all_action_id_null": all_action_null,
        "all_metadata_read_only": all_read_only,
    }


def main() -> None:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    source_shot = SCREENSHOTS / "11_extension_source_highlight.png"
    installed_shot = SCREENSHOTS / "12_extension_installed_sidepanel.png"
    report: dict[str, Any] = {
        "schema_version": "human-mode-extension-e2e/1.0",
        "task": "HM-041",
        "status": "fail",
        "runtime": "true unpacked MV3 in a fresh Playwright Chromium persistent profile",
        "interaction": "browser-chrome toolbar and permission gestures performed by the operator while the runner observed extension state",
        "recorded_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": f"{SOURCE_ORIGIN}/demo/live",
        "errors": [],
    }
    browser_errors = {category: 0 for category in BROWSER_ERROR_CATEGORIES}
    server: subprocess.Popen[bytes] | None = None
    proxy: ThreadingHTTPServer | None = None
    proxy_thread: threading.Thread | None = None
    context: BrowserContext | None = None
    try:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "human_mode.api:app", "--host", "127.0.0.1", "--port", str(UPSTREAM_PORT)],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_for_server(server, UPSTREAM)
        recorder = CompileRecorder()
        proxy = ThreadingHTTPServer(("127.0.0.1", PORT), recording_proxy(recorder))
        proxy_thread = threading.Thread(target=proxy.serve_forever, name="hm-extension-e2e-proxy", daemon=True)
        proxy_thread.start()
        with urlopen(f"{BACKEND}/api/health", timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("The local recording proxy did not become ready.")
        with tempfile.TemporaryDirectory(prefix="human-mode-hm041-") as profile, sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                profile,
                executable_path=bundled_chromium(playwright),
                headless=False,
                no_viewport=True,
                args=[
                    f"--disable-extensions-except={EXTENSION}",
                    f"--load-extension={EXTENSION}",
                    f"--host-resolver-rules=MAP {SOURCE_HOST} 127.0.0.1",
                    "--window-size=1600,1000",
                    "--no-first-run",
                    "--no-default-browser-check",
                ],
            )
            context.on(
                "console",
                lambda message: record_browser_error(browser_errors, "context_console")
                if message.type == "error"
                else None,
            )
            context.on("weberror", lambda _error: record_browser_error(browser_errors, "context_page"))
            worker = extension_worker(context)
            extension_id = worker.url.split("/")[2]
            worker.on(
                "console",
                lambda message: record_browser_error(browser_errors, "worker_console")
                if message.type == "error"
                else None,
            )
            worker.evaluate(
                """async ({ backend }) => {
                  await chrome.storage.local.set({ humanModeBackend: backend });
                }""",
                {"backend": BACKEND},
            )
            permission_before = worker.evaluate(
                "origin => chrome.permissions.contains({ origins: [origin] })", SOURCE_PATTERN
            )
            if permission_before:
                raise AssertionError("The mapped source origin was already granted before user action.")

            page = context.pages[0] if context.pages else context.new_page()
            page.on("pageerror", lambda _error: record_browser_error(browser_errors, "source_page"))
            page.goto(SOURCE_URL, wait_until="load")
            page.bring_to_front()
            user_agent = page.evaluate("navigator.userAgent")
            report["browser"] = {"user_agent": safe_text(user_agent), "distribution": "Playwright Chromium"}
            report["extension"] = {
                "id": extension_id,
                "version": "0.4.0",
                "manifest_version": 3,
                "panel_open_strategy": "chrome.action user gesture calls chrome.sidePanel.open for the active tab",
            }

            print("HM-041 READY: In the Chromium window, open Human Mode from the extension toolbar.", flush=True)
            wait_for(
                lambda: bool(worker.evaluate(
                    """async (origin) => {
                      const { humanModeActivePage } = await chrome.storage.session.get("humanModeActivePage");
                      return humanModeActivePage?.origin === origin && Number.isInteger(humanModeActivePage?.tabId);
                    }""",
                    SOURCE_ORIGIN,
                )),
                MANUAL_TIMEOUT_SECONDS,
                "The toolbar action did not record the sanitized active origin.",
                page,
            )
            print("TOOLBAR ACTION OBSERVED: Choose Make my view, then approve access only to northstar.test.", flush=True)
            wait_for(
                recorder.recorded.is_set,
                MANUAL_TIMEOUT_SECONDS,
                "No compile request was observed from the real side panel.",
                page,
            )
            permission_after = worker.evaluate(
                "origin => chrome.permissions.contains({ origins: [origin] })", SOURCE_PATTERN
            )
            if not permission_after:
                raise AssertionError("The active mapped origin was not granted after Make my view.")
            granted = worker.evaluate("chrome.permissions.getAll()")
            optional_grants = sorted(
                origin for origin in granted.get("origins", [])
                if "127.0.0.1" not in origin and "localhost" not in origin
            )
            granted_hosts = {urlsplit(origin.replace("*", "")).hostname for origin in optional_grants}
            if len(optional_grants) != 1 or granted_hosts != {SOURCE_HOST}:
                raise AssertionError(f"Unexpected non-local host grants: {optional_grants}")

            if recorder.error:
                raise AssertionError(f"The recording proxy rejected the compile exchange: {recorder.error}")
            if recorder.privacy is None or recorder.compile is None:
                raise AssertionError("The recording proxy did not retain privacy and authority evidence.")
            report["privacy"] = recorder.privacy
            report["compile"] = recorder.compile
            report["permission"] = {
                "before_user_action": permission_before,
                "after_user_action": permission_after,
                "granted_nonlocal_origins": optional_grants,
                "only_active_origin_added": True,
            }
            report["journey"] = {
                "toolbar_action_recorded_sanitized_origin": True,
                "real_sidepanel_used": True,
                "compile_request_from_extension_observed": True,
                "result_step_count": recorder.compile["step_count"],
            }

            print("RESULT READY: In the side panel, use Show on original page for Save progress or Send application.", flush=True)
            wait_for(
                lambda: page.locator(".human-mode-live-highlight").count() == 1,
                MANUAL_TIMEOUT_SECONDS,
                "No real source highlight was observed after the side-panel action.",
                page,
            )
            highlighted = page.locator(".human-mode-live-highlight")
            highlighted_id = highlighted.get_attribute("id")
            if highlighted_id not in SAFE_HIGHLIGHT_IDS:
                raise AssertionError("The highlighted evidence target could expose a visible field value; use a safe action button.")
            if page.locator("#human-mode-live-highlight-style").count() != 1:
                raise AssertionError("The extension-owned highlight style was not installed on user action.")
            outline = highlighted.evaluate("element => getComputedStyle(element).outlineStyle")
            if outline == "none":
                raise AssertionError("The source highlight was present but not visibly styled.")

            # Remove the URL canaries from browser chrome before any screenshot is written.
            page.evaluate("history.replaceState(null, '', '/demo/live')")
            highlighted.scroll_into_view_if_needed()
            highlighted.screenshot(path=source_shot)
            window_capture = capture_sidepanel_crop(installed_shot)
            report["highlight"] = {
                "source_selector": f"#{highlighted_id}",
                "extension_owned_style": True,
                "visible_outline": True,
                "window_capture": "pass" if window_capture else "not_available",
            }
            screenshots = [str(source_shot.relative_to(ROOT)).replace("\\", "/")]
            if window_capture:
                screenshots.append(str(installed_shot.relative_to(ROOT)).replace("\\", "/"))
            report["screenshots"] = screenshots
            report["screenshot_privacy"] = {
                "privacy_safe_crop": True,
                "raw_page_values_not_retained": True,
            }
            assert_adversarial_canaries_absent(report, [source_shot, installed_shot] if window_capture else [source_shot])

            print("REVERSIBILITY CHECK: Click Remove highlight in the same side-panel card.", flush=True)
            wait_for(
                lambda: page.locator(".human-mode-live-highlight").count() == 0,
                MANUAL_TIMEOUT_SECONDS,
                "The user-triggered highlight was not removed.",
                page,
            )
            if page.locator("#human-mode-live-highlight-style").count() != 0:
                raise AssertionError("The extension-owned highlight style remained after removal.")
            report["highlight"]["user_removed"] = True
            report["browser_error_counts"] = browser_errors
            browser_error_total = sum(browser_errors.values())
            report["errors"] = [] if browser_error_total == 0 else ["browser_error_count_nonzero"]
            if browser_error_total:
                raise AssertionError("Browser or extension errors were recorded.")
            report["status"] = "pass"
    except Exception as exc:
        report["failure_reason"] = "The extension journey did not complete."
        report["failure_type"] = type(exc).__name__
        report["browser_error_counts"] = browser_errors
        report["errors"] = [] if sum(browser_errors.values()) == 0 else ["browser_error_count_nonzero"]
        assert_adversarial_canaries_absent(report, [source_shot, installed_shot])
        raise
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass
        if proxy is not None:
            proxy.shutdown()
            proxy.server_close()
        if proxy_thread is not None:
            proxy_thread.join(timeout=5)
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
        EVIDENCE.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print("PASS: true unpacked MV3 toolbar, permission, capture, compile, privacy, authority, and reversible highlight journey")


if __name__ == "__main__":
    if "--check-evidence" in sys.argv[1:]:
        check_existing_evidence()
    else:
        main()
