from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


class IdCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name == "id" and value:
                self.ids.append(value)


def validate_html(path: Path) -> None:
    parser = IdCollector()
    parser.feed(path.read_text(encoding="utf-8"))
    duplicates = sorted({value for value in parser.ids if parser.ids.count(value) > 1})
    if duplicates:
        raise AssertionError(f"duplicate ids in {path.name}: {duplicates}")


def explicit_font_size(css: str, selector: str) -> float | None:
    """Return the last explicit pixel font-size on an exact selector."""
    result: float | None = None
    without_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for selector_list, declarations in CSS_RULE.findall(without_comments):
        if selector not in {item.strip() for item in selector_list.split(",")}:
            continue
        for size in re.findall(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", declarations):
            result = float(size)
    return result


def validate_readable_selectors(path: Path, selectors: tuple[str, ...]) -> None:
    css = path.read_text(encoding="utf-8")
    too_small: list[str] = []
    for selector in selectors:
        size = explicit_font_size(css, selector)
        if size is None or size < 12:
            too_small.append(f"{selector}={size if size is not None else 'missing'}")
    if too_small:
        raise AssertionError(f"meaningful text needs an explicit 12px minimum in {path.relative_to(ROOT)}: {too_small}")


def validate_public_language() -> None:
    public_files = (
        ROOT / "static" / "index.html",
        ROOT / "static" / "app.js",
        ROOT / "static" / "transit.html",
        ROOT / "static" / "toy.html",
        ROOT / "browser_extension" / "manifest.json",
        ROOT / "browser_extension" / "sidepanel.html",
        ROOT / "browser_extension" / "sidepanel.js",
    )
    forbidden = (
        "MEAT MODE",
        "MEAT runtime",
        "Interaction lens",
        "Action map",
        "Semantics verified",
        "semantic checks",
        "source-linked",
        "Verified local demo",
        "task meaning is locked",
        "meaning checks",
        "Supported decision-making",
        "Action and disclosure receipt",
        "Copy JSON",
        "Integrity SHA-256",
        "ActionGraph",
        "provenance",
        "deterministic code",
        "fixture mode",
        "transaction authority",
        "checkout authority",
        "supervised-session",
        "Sponsored placement",
        "Generated human-mode.json",
        "The web, compiled for you",
        "Dad's rules",
        "<option>Dad</option>",
        "Shared this one question",
        "Information sent",
        "Information shared",
        "Technical record",
        "technical website file",
        "Receipt JSON",
        "Human Mode reads the task on the page",
        "Human Mode finds the task",
        "Review before anything is sent",
        "The website receives only what the task needs.",
        "Collection and sharing are not implemented.",
        "Synthetic example",
        "Synthetic demo",
        "Synthetic website report",
        "Fictional baseline",
        "Fictional group totals",
        "Percentage points",
        "Technical settings",
        "Loading website evidence",
        "JSON.stringify(data.manifest",
    )
    internal_contract_exemptions = {
        ROOT / "browser_extension" / "sidepanel.js": (
            'const PROFILE_HISTORY_FIELD = "provenance";',
        ),
    }
    findings: list[str] = []
    for path in public_files:
        content = path.read_text(encoding="utf-8")
        for exact_identifier in internal_contract_exemptions.get(path, ()):
            if content.count(exact_identifier) != 1:
                findings.append(f"{path.relative_to(ROOT)}: missing exact internal identifier exemption")
            content = content.replace(exact_identifier, "", 1)
        content = content.casefold()
        for phrase in forbidden:
            if phrase.casefold() in content:
                findings.append(f"{path.relative_to(ROOT)}: {phrase}")
    if findings:
        raise AssertionError(f"public copy contains internal language: {findings}")

    required_copy = {
        ROOT / "static" / "index.html": (
            "Checked against the demo task",
            "How would you like to use this page?",
            "The goal and requirements do not change.",
            "These numbers are invented for this demo.",
            "Concept preview",
            "PicturePath still needs testing with children.",
            "Same-device supervision",
            "Ask only — this cannot buy.",
            "Used for this visit",
            "Trusted person",
            "does not contact anyone",
            "what information the real task plans to send",
            "Demo only · nothing will be sent",
        ),
        ROOT / "static" / "app.js": (
            "The goal and requirements stay the same as the original website.",
            "This saved demo already contains the steps",
            "No message was delivered.",
            "No activity was used to make these totals.",
            "not delivered to a real website or outside service",
            "You must provide",
            "You can skip",
            "Information the real task would send",
            "Demo record code",
        ),
        ROOT / "static" / "transit.html": (
            "No real website received information.",
        ),
        ROOT / "static" / "toy.html": (
            "grown-up's rules",
            "show one choice for review on this device",
            "Nothing is sent.",
        ),
        ROOT / "browser_extension" / "sidepanel.html": (
            "Make my view",
            "Draft — check page",
            "visible text and labels in one part of the page",
            "tries to find",
            "ClearStep shows one page item at a time.",
            "You reviewed this Human Mode draft.",
            "Continue the task on the original website.",
            "Nothing was sent or changed.",
        ),
        ROOT / "browser_extension" / "sidepanel.js": (
            "0 field values read",
            "0 website actions used",
            "Untested page — draft to check",
            "Not tested by Human Mode. Check this draft against the website.",
            "Human Mode tested this exact page on",
            "Not approved by this website.",
            "One page item at a time. Use Back and Next to review the whole path.",
            "Start with the main page items. Supporting details stay visible below.",
            "See what needs attention, what the page asks for, and what could happen.",
            "Spoken instructions are unavailable on this computer. All instructions remain visible.",
            "This page asks for:",
        ),
    }
    for path, phrases in required_copy.items():
        content = path.read_text(encoding="utf-8")
        missing = [phrase for phrase in phrases if phrase not in content]
        if missing:
            raise AssertionError(f"missing plain-language copy in {path.relative_to(ROOT)}: {missing}")


def main() -> None:
    for name in ("index.html", "transit.html", "toy.html"):
        validate_html(ROOT / "static" / name)
    validate_html(ROOT / "browser_extension" / "sidepanel.html")

    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    required = {
        "siteFrame", "adaptiveContent", "activateButton", "passportButton",
        "graphCanvas", "graphInspector", "studioContent", "verificationBadge",
        "showcaseButton", "demoDirector", "directorProgress", "stageCaption",
        "evidenceRibbon", "evidenceLabel", "modeTransition", "controlBar", "directorMute",
        "picturePathSetupDialog", "childRequestDialog", "startPicturePathButton",
        "extensionSetupButton", "extensionSetupDialog",
    }
    missing = [item for item in sorted(required) if f'id="{item}"' not in index]
    if missing:
        raise AssertionError(f"missing UI contract ids: {missing}")
    if 'class="sidebar"' in index:
        raise AssertionError("v0.3 must not regress to a permanent admin sidebar")
    primary_ui = index + (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    exposed_wording_controls = [phrase for phrase in ("Use AI wording", "Built-in wording") if phrase in primary_ui]
    if exposed_wording_controls:
        raise AssertionError(f"primary UI exposes wording implementation details: {exposed_wording_controls}")
    validate_public_language()

    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    if css.count("{") != css.count("}"):
        raise AssertionError("unbalanced CSS braces")
    required_motion_contracts = (
        "@media(prefers-reduced-motion:reduce)",
        "body.reduce-motion",
        ".compile-theatre",
        ".evidence-ribbon",
        ".demo-director",
    )
    missing_motion = [item for item in required_motion_contracts if item not in css]
    if missing_motion:
        raise AssertionError(f"missing v0.3 motion/accessibility contracts: {missing_motion}")

    app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    if "const demoScenes" not in app_js or "demoTotalDuration" not in app_js:
        raise AssertionError("missing Demo Director scene contract")
    if "demoScenes.reduce" not in app_js:
        raise AssertionError("demo duration must be derived from scene data")
    demo_block = app_js.split("const demoScenes = [", 1)[1].split("const demoTotalDuration", 1)[0]
    if "PicturePath" in demo_block or 'setScenario("toy")' in demo_block:
        raise AssertionError("PicturePath concept must stay outside the primary guided demo")
    picturepath_contracts = (
        "is-child-session", "openPicturePathSetup", "startPicturePath",
        "openChildRequest", "confirmChildRequest", "productSpeechText",
    )
    missing_picturepath = [item for item in picturepath_contracts if item not in app_js]
    if missing_picturepath:
        raise AssertionError(f"missing supervised PicturePath contracts: {missing_picturepath}")
    for speech_contract in (
        "speechChunks", "stepSpeechText", "normalizeSpeechLocale", "chooseSpeechVoice",
        "waitForSpeechVoice", "toggleDemoMute", "stopSpeaking", "tryDemoAdvance",
        "minimumElapsed", "narrationDone",
    ):
        if speech_contract not in app_js:
            raise AssertionError(f"missing complete narration contract: {speech_contract}")
    if "About 90 seconds" not in index:
        raise AssertionError("guided demo must not promise an exact duration by cutting narration")
    for setup_phrase in (
        "Opening this demo does not install the browser extension",
        "chrome://extensions", "Developer mode", "Load unpacked", "browser_extension",
        "pin <strong>Human Mode</strong>", "allow only that website",
    ):
        if setup_phrase not in index:
            raise AssertionError(f"missing normal-Chrome setup wording: {setup_phrase}")
    if "--public-small:12px" not in css or "--public-body:14px" not in css:
        raise AssertionError("missing readable public type scale")
    if "@media(min-width:1201px)" not in css or "height:calc(100vh - 319px);min-height:420px" not in css:
        raise AssertionError("missing short-height desktop density contract")
    density_block = css.split("/* HM-056:", 1)[1]
    if "font-size:" in density_block:
        raise AssertionError("desktop density pass must not reduce font sizes")
    validate_readable_selectors(
        ROOT / "static" / "styles.css",
        (
            ".evidence-copy strong",
            ".validation-strip button",
            ".source-button",
            ".meta-pill",
            ".loading-card",
            ".toast",
            ".code-block",
            ".compile-step em",
            ".integrity",
            ".receipt-section summary",
            ".panel-index",
            ".document-thumb",
        ),
    )
    validate_readable_selectors(
        ROOT / "static" / "demo.css",
        (
            ".hm-demo-banner",
            ".site-brand small",
            ".field-hint",
            "#submit-section>label",
            ".fine-print",
            ".side-link",
            ".market-tools",
            ".market-nav",
            ".filter-panel label",
            ".results-meta",
            ".ad-strip",
            ".market-product .rating",
            ".market-product .seller",
            ".market-product .shipping",
            ".market-product .sponsored",
            ".ask-card",
            ".parent-rules",
        ),
    )
    if "body.is-child-session" not in css or ".child-product-grid" not in css:
        raise AssertionError("missing separate PicturePath child-session layout")
    extension_css = (ROOT / "browser_extension" / "sidepanel.css").read_text(encoding="utf-8")
    if "HM-051: the installed side panel must be readable" not in extension_css:
        raise AssertionError("missing installed side-panel readability contract")
    extension_html = (ROOT / "browser_extension" / "sidepanel.html").read_text(encoding="utf-8")
    review_ids = {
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
    }
    missing_review_ids = sorted(item for item in review_ids if f'id="{item}"' not in extension_html)
    if missing_review_ids:
        raise AssertionError(f"missing installed side-panel review ids: {missing_review_ids}")
    for contract in (
        "@media(max-width:430px)",
        "@media(max-width:350px)",
        "@media(max-width:320px)",
        "@media(prefers-reduced-motion:reduce)",
        "overflow-wrap:anywhere",
        ".step-card.is-current",
        ".focus-group",
        ".trust-group",
    ):
        if contract not in extension_css:
            raise AssertionError(f"missing installed side-panel HM-060 layout contract: {contract}")
    validate_readable_selectors(
        ROOT / "browser_extension" / "sidepanel.css",
        (
            ".mode-name",
            ".mode-description",
            ".step-progress",
            ".speech-status",
            ".focus-group-title",
            ".trust-group-title",
            ".complete-kicker",
            ".review-complete-panel .complete-help",
            ".review-complete-panel .complete-consequence",
        ),
    )

    for html_name in ("index.html", "transit.html", "toy.html"):
        text = (ROOT / "static" / html_name).read_text(encoding="utf-8")
        for asset in re.findall(r'(?:src|href)="/static/([^"?#]+)', text):
            if not (ROOT / "static" / asset).exists():
                raise AssertionError(f"missing static asset referenced by {html_name}: {asset}")

    print("PASS: UI structure, plain public language, motion safeguards, unique IDs, and static assets")


if __name__ == "__main__":
    main()
