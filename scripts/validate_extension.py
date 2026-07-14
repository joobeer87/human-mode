from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "browser_extension"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("manifest_version") == 3, "Extension must use Manifest V3")
    require(manifest.get("version") == "0.4.0", "Extension version must match Human Mode v0.4.0")
    require(manifest.get("name") == "Human Mode — Clear Page View", "Extension name must describe the user-facing view")
    require(
        manifest.get("description") == "Make the current page easier to follow. Human Mode reads visible text and labels in one part, never what you typed, and never uses website buttons.",
        "Extension description must state the privacy and action boundary in plain language",
    )
    require("content_scripts" not in manifest, "Content scripts must be injected only after explicit user action")

    permissions = set(manifest.get("permissions", []))
    require(permissions == {"activeTab", "scripting", "sidePanel", "storage"}, f"Unexpected permissions: {permissions}")
    forbidden_permissions = {"tabs", "history", "cookies", "webRequest", "downloads", "clipboardRead", "nativeMessaging"}
    require(not (permissions & forbidden_permissions), "Extension requests a forbidden broad permission")

    optional_hosts = set(manifest.get("optional_host_permissions", []))
    require(optional_hosts == {"http://*/*", "https://*/*"}, "Arbitrary-site access must remain optional")
    fixed_hosts = set(manifest.get("host_permissions", []))
    require(fixed_hosts == {"http://127.0.0.1/*", "http://localhost/*"}, "Fixed host access must be local compiler only")

    required_files = {
        "background.js",
        "content.js",
        "sidepanel.html",
        "sidepanel.css",
        "sidepanel.js",
        "README.md",
        "PRIVACY_MODEL.md",
        "icons/icon16.png",
        "icons/icon32.png",
        "icons/icon48.png",
        "icons/icon128.png",
    }
    missing = sorted(path for path in required_files if not (EXT / path).is_file())
    require(not missing, f"Missing extension assets: {missing}")

    content = (EXT / "content.js").read_text(encoding="utf-8")
    require(".click(" not in content, "Content adapter must not click source elements")
    require(".submit(" not in content and "requestSubmit(" not in content, "Content adapter must not submit forms")
    require("cookies" in content and "local storage" in content, "Privacy boundary must be explicit in capture output")
    require("value:" not in content, "Captured element payload must not contain a value property")
    for phrase in (
        'const CONTENT_PROTOCOL = "human-mode-content/2"',
        'const ADAPTER_VERSION = "human-mode-live-adapter/0.4"',
        'const SNAPSHOT_VERSION = "human-mode-live-page/0.4"',
        "installedAdapter?.protocol === CONTENT_PROTOCOL",
        "installedAdapter?.adapter === ADAPTER_VERSION",
        "installedAdapter?.snapshot === SNAPSHOT_VERSION",
        'message?.type === "HM_STATUS_V2"',
        'message?.type === "HM_CAPTURE_PAGE_V2"',
        'message?.type === "HM_VERIFY_PROFILE_V2"',
        'message?.type === "HM_HIGHLIGHT_V2"',
        'message?.type === "HM_CLEAR_HIGHLIGHT_V2"',
        "schema_version: SNAPSHOT_VERSION",
    ):
        require(phrase in content, f"Versioned content protocol is missing: {phrase}")
    for old_message in (
        '"HM_CAPTURE_PAGE"', '"HM_HIGHLIGHT"', '"HM_CLEAR_HIGHLIGHT"',
        '"HM_STATUS_V1"', '"HM_CAPTURE_PAGE_V1"', '"HM_HIGHLIGHT_V1"', '"HM_CLEAR_HIGHLIGHT_V1"',
    ):
        require(old_message not in content, f"Old content message can race the versioned adapter: {old_message}")
    require("MAX = { headings: 40, textBlocks: 100, elements: 40 }" in content, "One task region must stop at 40 controls")
    for phrase in (
        "main, [role='main']",
        "header, nav, footer",
        "getClientRects().length",
        "rect.width > 0 && rect.height > 0",
        'matches?.(":disabled")',
        "unnamed_task_controls",
        "ambiguous_task_regions",
        "ambiguous_label_reference",
        "unsupported_shadow_controls",
        "ambiguous_task_buttons",
        "ambiguous_control_identity",
        "ambiguous_control_group",
        "task_region_too_large",
        "captureTaskRegion",
        "stableHash",
        "control_groups: controlGroups",
        "ownedDataControls",
        "ownedDataControls.length !== members.length",
        "radioNameFor",
        "candidate.form === formOwner",
        "candidate.getRootNode() === root",
        "nativeCohort.length !== members.length",
        "capturedSourceNodes = new Map()",
        "currentMatches.length !== 1",
        "currentMatches[0] !== capturedTarget",
        "validProfileRegistry",
        "matchingProfileForPage",
        "profileSelection",
        "container !== genericRegion && !genericRegion.contains(container)",
        "selected.controls.some((control) => !genericSelection.selected.controls.includes(control))",
        "profileFingerprintFor",
        "element.options.some((label, optionIndex) => label !== expected.option_labels[optionIndex])",
        "buildCapture([], selectedMode)",
        "verifyProfile",
        'profile.verification_status',
        "NON_PUBLIC_PROFILE_HOSTS",
        "NON_PUBLIC_PROFILE_SUFFIXES",
        "validUtcTimestamp",
        "new Set(fingerprints).size === fingerprints.length",
        "expected.grouped_decisions.length !== 0",
    ):
        require(phrase in content, f"Task-region gate is missing: {phrase}")
    require('["input", "select", "textarea", "button"]' in content, "V1 profiles must not admit links")
    require("control.disabled !== false" in content, "V1 profiles must not admit disabled controls")
    require('getAttribute("value")' not in content, "Source labels must not fall back to a value attribute")
    require(not re.search(r"\.checked\b", content), "Source labels must not read checked state")
    require(
        content.count('getAttribute("name")') == 1
        and 'radioNameFor = (element) => element.getAttribute("name")' in content,
        "Exact radio names may be read once for transient native-group comparison only",
    )
    highlight_gate = content.split("const highlight =", maxsplit=1)[1].split("const style =", maxsplit=1)[0]
    require(
        highlight_gate.index("currentMatches[0] !== capturedTarget") < highlight_gate.index("clearHighlight();"),
        "Highlight drift must fail before any page mutation",
    )
    require("a[href]" not in content, "Page links must remain outside the live task-control capture")
    require("querySelector(profile" not in content, "Profile data must never execute as a source selector")

    panel_html = (EXT / "sidepanel.html").read_text(encoding="utf-8")
    panel_js = (EXT / "sidepanel.js").read_text(encoding="utf-8")
    panel_css = (EXT / "sidepanel.css").read_text(encoding="utf-8")
    for control_id in (
        "modeDescription",
        "stepProgress",
        "stepAnnouncement",
        "stepBackButton",
        "stepNextButton",
        "readStepButton",
        "stopReadingButton",
        "speechStatus",
        "reviewCompletePanel",
        "reviewCompleteTitle",
    ):
        require(f'id="{control_id}"' in panel_html, f"Side panel is missing HM-060 control: {control_id}")
    for accessibility_contract in (
        'id="stepAnnouncement" role="status" aria-live="polite" aria-atomic="true"',
        'id="speechStatus" role="status" aria-live="polite" aria-atomic="true"',
        'id="reviewCompletePanel" aria-labelledby="reviewCompleteTitle" hidden',
        'id="stepList" aria-label="Steps from this page"',
    ):
        require(accessibility_contract in panel_html, f"Side panel is missing accessible review markup: {accessibility_contract}")
    require('id="stepList" aria-live=' not in panel_html, "The whole step list must not repeatedly announce on navigation")
    for review_copy in (
        "ClearStep shows one page item at a time.",
        "Human Mode review complete",
        "You reviewed this Human Mode draft.",
        "Continue the task on the original website.",
        "Nothing was sent or changed.",
        "Human Mode did not use any website buttons.",
    ):
        require(review_copy in panel_html, f"Side panel is missing safe review copy: {review_copy}")
    for phrase in (
        "Make my view",
        "Draft — check page",
        "0 field values read",
        "0 website actions used",
        "visible text and labels in one part of the page",
        "tries to find",
        "View only · Checking local app",
        "Local Human Mode app address",
        "http://127.0.0.1:8001",
        "This must be the Human Mode app running on this computer.",
    ):
        require(phrase in panel_html, f"Side panel is missing plain-language contract: {phrase}")
    require("Human Mode finds the information" not in panel_html, "Draft wording must not claim that Human Mode always finds the right information")
    for phrase in (
        "Tested on ",
        "Untested page — draft to check",
        "Made-up example — draft to check",
        "Sample view — draft to check",
        "Human Mode tested this exact page on",
        "Not approved by this website.",
        "Reading visible text and labels in one part of the page",
        "0 field values read",
        "0 website actions used",
        "View only · Local app connected",
        "View only · Start local app",
        "View only · Update local app",
        "Start the local Human Mode app before making this view. Nothing was read.",
        "Use the Human Mode app running on this computer.",
        "This Human Mode extension and local app need the same version. Update or restart both, then try again.",
        "Human Mode stopped because the local app returned an unsafe view.",
    ):
        require(phrase in panel_js, f"Side panel script is missing plain-language contract: {phrase}")
    for phrase in (
        'const SERVICE_ADDRESS_KEY = "humanModeServiceAddressV1"',
        'const DEFAULT_SERVICE_ADDRESS = "http://127.0.0.1:8001"',
        'api: "human-mode-extension-api/1"',
        'adapter: "human-mode-live-adapter/0.4"',
        'snapshot: "human-mode-live-page/0.4"',
        'result: "human-mode-live-result/0.4"',
        'profiles: PROFILE_LIST_VERSION',
        r"/^http:\/\/(?:localhost|127\.0\.0\.1)(?::[1-9]\d{0,4})?\/?$/i.test(raw)",
        'parsed.protocol !== "http:"',
        '["localhost", "127.0.0.1"].includes(parsed.hostname)',
        "parsed.username",
        "parsed.password",
        'parsed.pathname !== "/"',
        "parsed.search",
        "parsed.hash",
        "/api/extension/v1/health",
        "/api/extension/v1/capabilities",
        "/api/extension/v1/profiles",
        "/api/extension/v1/compile",
        "body: JSON.stringify({ versions: CONTRACT_VERSIONS })",
        "versions: CONTRACT_VERSIONS",
        "request: { page: snapshot, mode: selectedMode, user_goal: userGoal || null }",
        "candidate.authority.read_only === true",
        "candidate.capture[key] === false",
        "state.capabilities?.supported_modes?.includes(selectedMode)",
        'const CONTENT_PROTOCOL = "human-mode-content/2"',
        'type: "HM_STATUS_V2"',
        'type: "HM_CAPTURE_PAGE_V2"',
        'type: "HM_VERIFY_PROFILE_V2"',
        'type: "HM_HIGHLIGHT_V2"',
        'type: "HM_CLEAR_HIGHLIGHT_V2"',
        "contentStatus.protocol !== CONTENT_PROTOCOL",
        "contentStatus.adapter !== CONTRACT_VERSIONS.adapter",
        "contentStatus.snapshot !== CONTRACT_VERSIONS.snapshot",
        "response.snapshot.schema_version !== CONTRACT_VERSIONS.snapshot",
        "result.mode === selectedMode",
        "result.source_url === sourceUrl",
        "result.read_only === true",
        'result.compiler === "deterministic-live"',
        "result.privacy?.values_transmitted === false",
        "result.verification?.passed === true",
        "Array.isArray(result.verification?.checks)",
        "isNonNegativeInteger(result.extraction?.required_controls)",
        "isNonNegativeInteger(result.extraction?.optional_controls)",
        "isNonNegativeInteger(result.extraction?.source_links)",
        "Array.isArray(result.warnings)",
        "result.steps.length > 0",
        "step.action_id === null",
        "step.metadata?.read_only === true",
        'typeof step.metadata?.source_selector === "string"',
        "validProfileEnvelope(profileEnvelope)",
        'profile.verification_status !== "verified"',
        "recheckCapturedProfile",
        "MAX_PROFILE_RESPONSE_BYTES",
        'response.headers?.get?.("content-length")',
        "response.body?.getReader",
        "await reader.cancel()",
        "reference?.locator === step?.metadata?.source_selector",
        "choice?.label === expectedControl.option_labels[choiceIndex]",
    ):
        require(phrase in panel_js, f"Extension runtime boundary is missing: {phrase}")
    require(panel_js.count('redirect: "error"') == 4, "Every loopback request must reject redirects")
    require('["input", "select", "textarea", "button"]' in panel_js, "Panel profile validation must reject links")
    require("control.disabled !== false" in panel_js, "Panel profile validation must reject disabled controls")
    require("expected.grouped_decisions.length !== 0" in panel_js, "Panel must reject v1 grouped-decision profiles")
    require("new Set(fingerprints).size === fingerprints.length" in panel_js, "Profile fingerprints must be unique")
    require("humanModeBackend" not in panel_js, "The extension must ignore the old broad service-address setting")
    require("/api/live/compile" not in panel_js, "The extension must compile only through the isolated service contract")
    require("/api/live/sample" not in panel_js, "The production side panel must not call the showcase sample route")
    require("choice-list" in panel_js and "choice-list" in panel_css, "Grouped choices must remain visible as a plain list")
    require("choice-source-button" in panel_js and "choice-source-button" in panel_css, "Each grouped choice needs an explicit source-only control")
    require("ambiguous_control_identity" in panel_js, "Stable identity collisions need a plain fail-closed message")
    require("ambiguous_control_group" in panel_js, "Ambiguous radio groups need a plain fail-closed message")
    for phrase in (
        'clearstep: "One page item at a time. Use Back and Next to review the whole path."',
        'focus: "Start with the main page items. Supporting details stay visible below."',
        'trust: "See what needs attention, what the page asks for, and what could happen."',
        'elements.steps.append(makeStepCard(step, "is-current"))',
        'text(elements.stepProgress, `Step ${index + 1} of ${total}`)',
        'text(elements.stepNext, index === total - 1 ? "Finish review" : "Next")',
        'elements.stepBack?.addEventListener("click", () => moveClearStep(-1))',
        'elements.stepNext?.addEventListener("click", () => moveClearStep(1))',
        "if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return",
        'event.target?.closest?.("a, button, input, select, textarea, [contenteditable=\'true\']")',
        "const highlightCleared = await clearOwnedHighlight()",
        "voice?.localService === true",
        "const speechChunks = (value, maxLength = 160)",
        "state.speechQueue = [...chunks]",
        "speakNextSpeechChunk(token, voice)",
        'finishSpeech(token, "Reading complete.")',
        "Math.max(12000, wordCount * 1000)",
        'card.querySelector(".step-title")?.textContent',
        'card.querySelector(".step-prompt")?.textContent',
        'card.querySelector(".complete-help")?.textContent',
        'card.querySelector(".complete-consequence")?.textContent',
        '"Spoken instructions are unavailable on this computer. All instructions remain visible."',
        'stopSpeech("Reading stopped. All instructions remain visible.")',
        'appendStepGroup("focus-group", "Start here"',
        'appendStepGroup("focus-group", "More from this page"',
        'appendStepGroup("trust-group", "Check first"',
        'appendStepGroup("trust-group", "What could happen"',
        'appendStepGroup("trust-group", "Other page items"',
        'const requestText = `This page asks for: ${item}.`',
        "step.data_disclosed.length > 40",
        "step.data_disclosed.every((item) => panelText(item, 500))",
    ):
        require(phrase in panel_js, f"HM-060 side-panel behavior is missing: {phrase}")
    require(
        "elements.reviewComplete.replaceChildren" not in panel_js,
        "Review completion must preserve the labelled static panel instead of replacing its accessible title",
    )
    require("content:attr(data-step-position)" in panel_css, "Step badges must use the stable compiled step number")
    require("counter-increment:steps" not in panel_css, "Reordered or single-card views must not renumber steps with a CSS counter")
    require("audio_text" not in panel_js, "Narration must be derived from the complete visible step, not an alternate script")
    trust_request_block = panel_js.split("const requestText =", maxsplit=1)[1].split("const source =", maxsplit=1)[0]
    require("sent" not in trust_request_block.casefold(), "Trust request copy must not say information was sent")
    require("shared" not in trust_request_block.casefold(), "Trust request copy must not say information was shared")
    profile_path = ROOT / "static" / "profiles" / "bank-of-canada-currency-converter.json"
    require(profile_path.is_file(), "The tested public page needs a versioned supported-site profile")
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    require(profile.get("schema_version") == "human-mode-supported-site-profile/1", "Wrong profile schema")
    require(profile.get("verification_status") == "migration-pending", "Migrated evidence must stay pending until a profile-aware installed run")
    require(profile.get("expected", {}).get("grouped_decisions") == [], "V1 profiles cannot fingerprint grouped decisions")
    require(
        all(
            control.get("disabled") is False
            and isinstance(control.get("option_labels"), list)
            and len(control["option_labels"]) == control.get("option_count")
            for control in profile.get("expected", {}).get("controls", [])
        ),
        "The canonical profile must include exact ordered labels for enabled controls",
    )
    for page_specific_value in (
        "https://www.bankofcanada.ca/rates/exchange/currency-converter/",
        "2026-07-13T08:53:24Z",
        "2026-07-27T07:05:12Z",
        "lookupForm",
        "Switch currencies.",
        "bank-of-canada-currency-converter-2026-07-14-migration",
    ):
        require(page_specific_value not in panel_js, f"Page-specific profile evidence remains in presentation code: {page_specific_value}")
    for forbidden_profile_coupling in ("TESTED_PUBLIC_PAGE", "matchesTestedPageFingerprint", "stepTitlesByMode", "controlCount: 6"):
        require(forbidden_profile_coupling not in panel_js, f"Legacy tested-page coupling remains: {forbidden_profile_coupling}")
    for phrase in (
        "matchedTestedProfile",
        "profile.expected.step_semantics_by_mode",
        "PROFILE_SCOPE_KEYS.every",
        "profileFromEvidence",
        'profile.verification_status !== "verified"',
        "profileTestDate(profile)",
        "checkedProfile = await recheckCapturedProfile",
        "renderResult(result, scope, snapshot.url, checkedProfile)",
    ):
        require(phrase in panel_js, f"Profile-driven trust gate is missing: {phrase}")
    for phrase in ("One part of this page was checked", "other page items were left out"):
        require(phrase in f"{panel_html}\n{panel_js}", f"Side panel is missing the public scope summary: {phrase}")
    for phrase in (
        "more than one possible task",
        "page item has no clear label",
        "too many page items",
        "more than one label",
        "same name",
        "cannot check safely yet",
        "Nothing was sent.",
    ):
        require(phrase in panel_js, f"Side panel is missing a plain fail-closed explanation: {phrase}")
    for phrase in ("page region", "controls checked", "controls left out", "control with no clear label"):
        require(phrase not in f"{panel_html}\n{panel_js}", f"Side panel exposes technical task-scope wording: {phrase}")
    require("isCountOnlyScope(response.scope)" in panel_js, "Malformed or non-count scope evidence must stop before the API request")
    require("await clearResult()" in panel_js, "A new read must remove stale result and highlight state first")
    health_gate = panel_js.index("if (!await checkBackend())")
    stale_clear = panel_js.index("await clearResult()", health_gate)
    page_capture = panel_js.index("await captureCurrentPage(selectedMode)", stale_clear)
    require(health_gate < stale_clear < page_capture, "Local app health must be checked before clearing a result or requesting page access")
    handshake = panel_js.split("const checkBackend = async () =>", maxsplit=1)[1].split("const hostFrom", maxsplit=1)[0]
    health_fetch = handshake.index("/api/extension/v1/health")
    capability_fetch = handshake.index("/api/extension/v1/capabilities")
    capability_validation = handshake.index("compatibleCapabilities(capabilities)")
    profile_fetch = handshake.index("/api/extension/v1/profiles")
    profile_validation = handshake.index("validProfileEnvelope(profileEnvelope)")
    connected_state = handshake.index('setRuntimeState("connected")')
    require(
        health_fetch < capability_fetch < capability_validation < profile_fetch < profile_validation < connected_state,
        "Health, capability, and profile negotiation must finish before the runtime is treated as ready",
    )
    compile_flow = panel_js.split("const compile = async () =>", maxsplit=1)[1].split("const loadBackend", maxsplit=1)[0]
    require(
        compile_flow.index("await checkBackend()")
        < compile_flow.index("state.capabilities?.supported_modes?.includes(selectedMode)")
        < compile_flow.index("await clearResult()")
        < compile_flow.index("await captureCurrentPage(selectedMode)")
        < compile_flow.index("await compileSnapshot")
        < compile_flow.index("await recheckCapturedProfile")
        < compile_flow.index("renderResult(result, scope, snapshot.url, checkedProfile)"),
        "A fresh compatible handshake and selected-mode check must precede permission, capture, and compilation",
    )
    content_flow = panel_js.split("const captureCurrentPage = async (selectedMode) =>", maxsplit=1)[1].split(
        "const isNonNegativeInteger", maxsplit=1
    )[0]
    require(
        content_flow.index("chrome.scripting.executeScript")
        < content_flow.index('type: "HM_STATUS_V2"')
        < content_flow.index("contentStatus.snapshot !== CONTRACT_VERSIONS.snapshot")
        < content_flow.index('type: "HM_CAPTURE_PAGE_V2"'),
        "The current injected content protocol must be verified before page capture",
    )
    require(
        "const alreadyGranted = await chrome.permissions.contains" in panel_js
        and "if (!alreadyGranted)" in panel_js,
        "An existing exact-origin permission must bypass a second permission request",
    )
    require(
        "humanModeRenderReceipt" in panel_js
        and "await recordRenderReceipt(result)" in panel_js
        and "getAnimations" in panel_js
        and "Promise.allSettled" in panel_js
        and 'querySelectorAll(".step-card")' in panel_js
        and "getBoundingClientRect()" in panel_js,
        "Live result rendering must leave a DOM-derived count-only visible-render receipt",
    )
    for phrase in ("semantic checks", "Semantics verified", "Compile this page", "source-linked"):
        require(phrase.casefold() not in f"{panel_html}\n{panel_js}".casefold(), f"Side panel exposes internal wording: {phrase}")
    require("response.text()" not in panel_js, "Side panel must not expose raw service responses")
    for forbidden_service_text in ("response.detail", "response.message", "envelope.detail", "envelope.message"):
        require(forbidden_service_text not in panel_js, "Side panel must not expose service-provided error text")
    require("width:1px;height:1px" in panel_css, "Hidden mode controls must not create horizontal overflow")
    require(
        '.runtime-state[data-connection="incompatible"]' in panel_css,
        "An incompatible local app must not look connected",
    )
    require(
        ".kind-tag,.required-tag,.optional-tag,.risk-tag{font-size:12px}" in panel_css,
        "Meaningful step tags must be at least 12px at default zoom",
    )
    require(
        ".source-line,.compiler-rail b,.compiler-rail span,.compiler-rail small,.proof-strip span{font-size:12px}" in panel_css
        and ".goal-field small{font-size:12px}" in panel_css,
        "The optional marker and visible stage numbers must be at least 12px at default zoom",
    )
    for presentation_contract in (
        "[hidden]{display:none!important}",
        ".step-card.is-current",
        ".focus-group",
        ".focus-group-title",
        ".supporting-context",
        ".trust-group",
        ".trust-group-title",
        ".consequences",
        ".optional",
        ".complete-help",
        ".complete-consequence",
        "overflow-wrap:anywhere",
        "min-height:44px",
        ":focus-visible",
        "@media(max-width:430px)",
        "@media(max-width:350px)",
        "@media(max-width:320px)",
        "@media(prefers-reduced-motion:reduce)",
        ".result-panel:not([data-mode=\"clearstep\"])",
    ):
        require(presentation_contract in panel_css, f"HM-060 presentation CSS is missing: {presentation_contract}")

    review_helper_path = ROOT / "scripts" / "open_extension_review.ps1"
    require(review_helper_path.is_file(), "Missing normal-Chrome review helper")
    review_helper = review_helper_path.read_text(encoding="utf-8")
    for phrase in ("chrome://extensions", "browser_extension", "Invoke-RestMethod", "Start-Process", "[switch]$Open"):
        require(phrase in review_helper, f"Normal-Chrome review helper is missing: {phrase}")
    for forbidden in ("--load-extension", "--user-data-dir", "New-ItemProperty", "Set-ItemProperty", "Remove-ItemProperty", "reg.exe"):
        require(forbidden.casefold() not in review_helper.casefold(), f"Review helper must not automate browser installation or policy: {forbidden}")
    require(not re.search(r"[A-Za-z]:\\", review_helper), "Review helper must compute local paths at runtime")

    scope_fixtures = ROOT / "static" / "live_scope"
    required_scope_fixtures = {
        "nav_heavy.html",
        "tied_forms.html",
        "unlabelled_control.html",
        "oversized_region.html",
        "smallest_group.html",
        "role_form.html",
        "option_label_canary.html",
        "deep_source.html",
        "hostile_highlight.html",
        "form_ownership.html",
        "duplicate_id.html",
        "aria_label_region.html",
        "hidden_text_canary.html",
        "heading_limit.html",
        "duplicate_aria_ids.html",
        "open_shadow_control.html",
        "duplicate_buttons.html",
        "hidden_styles.html",
        "dynamic_required.html",
        "radio_group.html",
        "checkbox_group.html",
        "identity_collision.html",
        "multiple_radio_groups.html",
        "composite_radio_fieldset.html",
        "radio_long_name_groups.html",
        "radio_whitespace_name_groups.html",
        "radio_external_peer.html",
        "radio_form_override.html",
        "unrelated_shadow_control.html",
        "profile_narrowing.html",
    }
    missing_scope_fixtures = sorted(name for name in required_scope_fixtures if not (scope_fixtures / name).is_file())
    require(not missing_scope_fixtures, f"Missing task-region fixtures: {missing_scope_fixtures}")
    profile_fixture = (scope_fixtures / "profile_narrowing.html").read_text(encoding="utf-8")
    require(
        '<form id="genericTask"' in profile_fixture
        and '<section id="profileTask"' in profile_fixture
        and profile_fixture.index('<form id="genericTask"') < profile_fixture.index('<section id="profileTask"'),
        "Profile fixture must prove descendant narrowing inside one independently safe outer task",
    )

    live_harness = (ROOT / "scripts" / "live_adapter_smoke.py").read_text(encoding="utf-8")
    extension_harness = (ROOT / "scripts" / "extension_e2e.py").read_text(encoding="utf-8")
    for fixture_name in (
        "duplicate_aria_ids.html",
        "open_shadow_control.html",
        "duplicate_buttons.html",
        "hidden_styles.html",
        "dynamic_required.html",
        "radio_group.html",
        "checkbox_group.html",
        "identity_collision.html",
        "multiple_radio_groups.html",
        "composite_radio_fieldset.html",
        "radio_long_name_groups.html",
        "radio_whitespace_name_groups.html",
        "radio_external_peer.html",
        "radio_form_override.html",
        "unrelated_shadow_control.html",
    ):
        require(fixture_name in live_harness, f"Live harness is missing HM-042 fixture: {fixture_name}")
    for canary in (
        "OUTSIDE_SCOPE_CANARY",
        "SHADOW_VALUE_CANARY",
        "HIDDEN_TYPE_CANARY",
        "DISPLAY_NONE_CANARY",
        "VISIBILITY_HIDDEN_CANARY",
        "OPACITY_ZERO_CANARY",
        "ZERO_SIZE_CANARY",
        "RADIO_VALUE_CANARY",
        "RADIO_CHECKED_CANARY",
    ):
        require(canary in live_harness, f"Live harness is missing HM-042 canary assertion: {canary}")
        require(canary in extension_harness, f"Extension evidence checker is missing HM-042 canary: {canary}")
    for canary in (
        "CHECKBOX_VALUE_CANARY",
        "CHECKBOX_CHECKED_CANARY",
        "RADIO_NAME_ONE_CANARY",
        "RADIO_NAME_TWO_CANARY",
        "RADIO_MULTI_VALUE_CANARY",
        "RADIO_MULTI_CHECKED_CANARY",
        "COMPOSITE_TEXT_VALUE_CANARY",
        "COMPOSITE_RADIO_NAME_CANARY",
        "COMPOSITE_RADIO_VALUE_CANARY",
        "COMPOSITE_RADIO_CHECKED_CANARY",
        "LONG_RADIO_NAME_ONE_CANARY",
        "LONG_RADIO_NAME_TWO_CANARY",
        "LONG_RADIO_VALUE_ONE_CANARY",
        "LONG_RADIO_VALUE_TWO_CANARY",
        "RADIO_WHITESPACE_NAME_CANARY",
        "WHITESPACE_RADIO_VALUE_ONE_CANARY",
        "WHITESPACE_RADIO_VALUE_TWO_CANARY",
        "EXTERNAL_RADIO_NAME_CANARY",
        "EXTERNAL_RADIO_VALUE_ONE_CANARY",
        "EXTERNAL_RADIO_VALUE_TWO_CANARY",
        "EXTERNAL_RADIO_VALUE_OUTSIDE_CANARY",
        "FORM_OVERRIDE_RADIO_NAME_CANARY",
        "FORM_OVERRIDE_RADIO_VALUE_ONE_CANARY",
        "FORM_OVERRIDE_RADIO_VALUE_TWO_CANARY",
        "FORM_OVERRIDE_TEXT_VALUE_CANARY",
    ):
        require(canary in live_harness, f"Live harness is missing HM-043 grouping canary: {canary}")
    for phrase in (
        "compile_fixture_through_api",
        "assert_read_only_source_linked",
        'hidden_controls_omitted"] == 5',
        'dynamic_before["required"] is False',
        'dynamic_before_code["required"] is False',
        'dynamic_after["required"] is True',
        'dynamic_after_code["required"] is True',
        '"value" not in element and "checked" not in element',
        'radio_result["extraction"]["required_controls"] == 1',
        'capture_identity(radio_capture["snapshot"])',
        'capture_identity(checkbox_capture["snapshot"])',
        'radio_step["metadata"]["selection_mode"] == "one"',
        'checkbox_step["metadata"]["selection_mode"] == "many"',
        'all(not node.dependencies for node in radio_mode_results[0].graph.nodes)',
        'radio_mode_results[0].graph.edges == []',
        'choice_buttons = visible_card.locator(".choice-source-button")',
        '"type": "HM_HIGHLIGHT_V2", "selector": expected_selector',
        "window.__HUMAN_MODE_LIVE_ADAPTER__ = true",
        "{type:'HM_STATUS_V2'}",
        "{type:'HM_CAPTURE_PAGE_V2', profiles:[], mode:'clearstep'}",
        "window.__hmContentStatus.adapter = 'human-mode-live-adapter/other'",
        "window.__hmCompileResult.mode = 'trust'",
        "window.__hmCompileResult.source_url = 'https://wrong.example.test/SERVER_ERROR_PAGE_TEXT_CANARY'",
        "window.__hmCompileResult.compiler = 'gpt-5.6-live'",
        "window.__hmCompileResult.privacy.values_transmitted = true",
        "delete window.__hmCompileResult.steps[0].prompt",
        '"reason": "The matching page item changed. Make the view again."',
        "duplicated_highlight == replaced_highlight",
        "browser_error_counts",
        "assert_canaries_absent_from_files",
        '"schema_version": "human-mode-live-adapter-smoke/1.4"',
        '"task": "HM-060"',
        '"profile_descendant_narrowing"',
        '"profile_option_fingerprint"',
        '"profile_pending_suppression"',
        '"profile_post_compile_recheck"',
        '"redirect_handling"',
        '"clearstep_step_review"',
        '"clearstep_keyboard_navigation"',
        '"local_step_narration"',
        '"focus_hierarchy"',
        '"trust_hierarchy"',
        '"panel_text_floor"',
        '"panel_narrow_reflow"',
        '"panel_reduced_motion"',
        '"Spoken instructions are unavailable on this computer. All instructions remain visible."',
        '"Reading stopped. All instructions remain visible."',
        '"HM_CLEAR_HIGHLIGHT_V2"',
        "PROFILE_EXCLUDED_LIST_CANARY",
        "changed_label_recheck",
        "reordered_label_recheck",
        '"profiles", "permission-check"',
        '"compile", "profile-verify"',
        'options.get("redirect") == "error"',
    ):
        require(phrase in live_harness, f"Live harness is missing HM-042 evidence gate: {phrase}")
    require("browser_error_counts" in extension_harness, "Extension harness must retain category/count-only browser errors")
    require("message.text" not in extension_harness, "Extension harness must not retain raw browser console text")
    require('self.error = safe_text' not in extension_harness, "Extension harness must not retain raw compile exception text")
    require('failure_reason\"] = safe_text' not in extension_harness, "Extension harness must not retain raw failure exception text")
    require("msg.text" not in live_harness, "Live harness must not retain raw browser console text")

    for script in ("background.js", "content.js", "sidepanel.js"):
        subprocess.run(["node", "--check", str(EXT / script)], check=True, capture_output=True, text=True)

    public_preflight = (ROOT / "scripts" / "approved_live_demo_preflight.py").read_text(encoding="utf-8")
    for forbidden_operation in (
        "page.content(",
        ".input_value(",
        ".click(",
        ".fill(",
        ".press(",
        ".select_option(",
        ".set_input_files(",
        ".screenshot(",
    ):
        require(forbidden_operation not in public_preflight, f"Public preflight must not use {forbidden_operation}")
    for required_boundary in (
        "captureTaskRegion",
        "robots_allows_page",
        "field_values_read",
        "website_actions_used",
        "raw_dom_retained",
        "raw_labels_retained",
        "screenshots_retained",
    ):
        require(required_boundary in public_preflight, f"Public preflight is missing {required_boundary}")
    require("catalog.loc.gov" not in public_preflight, "Disallowed or unclear catalog hosts must not be preflight targets")

    public_extension = (ROOT / "scripts" / "approved_live_extension_e2e.py").read_text(encoding="utf-8")
    for forbidden_operation in (
        "page.content(",
        ".input_value(",
        ".click(",
        ".fill(",
        ".press(",
        ".select_option(",
        ".set_input_files(",
        ".screenshot(",
    ):
        require(forbidden_operation not in public_extension, f"Public extension runner must not use {forbidden_operation}")
    for required_boundary in (
        "recording_proxy",
        "EXPECTED_GRANTED_ORIGINS",
        "delivered_count",
        "render_receipt_matches",
        "trust_ui_rendered_after_forward",
        "scroll_to_safe_viewport",
        "visible_viewport_control_count",
        "to_field_match",
        "completed_without_second_permission_gesture",
        "no_second_grant_event",
        "main_frame_navigations_after_instrumentation",
        '"public_page_screenshots_retained": False',
        '"website_actions_used": 0',
    ):
        require(required_boundary in public_extension, f"Public extension runner is missing {required_boundary}")

    print("PASS: MV3 manifest, task-region and public-page gates, privacy boundary, assets, and JavaScript syntax")


if __name__ == "__main__":
    main()
