from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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


def validate_public_language() -> None:
    public_files = (
        ROOT / "static" / "index.html",
        ROOT / "static" / "app.js",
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
    )
    findings: list[str] = []
    for path in public_files:
        content = path.read_text(encoding="utf-8").casefold()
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
            "This demo shows fictional group totals.",
            "Concept preview",
            "PicturePath still needs testing with children.",
            "Same-device supervision",
            "Ask only — this cannot buy.",
        ),
        ROOT / "static" / "app.js": (
            "The goal and requirements stay the same as the original website.",
            "Collection and sharing are not implemented.",
        ),
        ROOT / "browser_extension" / "sidepanel.html": ("Make my view", "Draft — check page"),
        ROOT / "browser_extension" / "sidepanel.js": (
            "0 field values read",
            "0 website actions used",
            "Tested by Human Mode. Not approved by this website.",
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

    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    required = {
        "siteFrame", "adaptiveContent", "activateButton", "passportButton",
        "graphCanvas", "graphInspector", "studioContent", "verificationBadge",
        "showcaseButton", "demoDirector", "directorProgress", "stageCaption",
        "evidenceRibbon", "evidenceLabel", "modeTransition", "controlBar", "directorMute",
        "picturePathSetupDialog", "childRequestDialog", "startPicturePathButton",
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
    for speech_contract in ("speechChunks", "stepSpeechText", "toggleDemoMute", "stopSpeaking"):
        if speech_contract not in app_js:
            raise AssertionError(f"missing complete narration contract: {speech_contract}")
    if "--public-small:12px" not in css or "--public-body:14px" not in css:
        raise AssertionError("missing readable public type scale")
    if "body.is-child-session" not in css or ".child-product-grid" not in css:
        raise AssertionError("missing separate PicturePath child-session layout")
    extension_css = (ROOT / "browser_extension" / "sidepanel.css").read_text(encoding="utf-8")
    if "HM-051: the installed side panel must be readable" not in extension_css:
        raise AssertionError("missing installed side-panel readability contract")

    for html_name in ("index.html", "transit.html", "toy.html"):
        text = (ROOT / "static" / html_name).read_text(encoding="utf-8")
        for asset in re.findall(r'(?:src|href)="/static/([^"?#]+)', text):
            if not (ROOT / "static" / asset).exists():
                raise AssertionError(f"missing static asset referenced by {html_name}: {asset}")

    print("PASS: UI structure, plain public language, motion safeguards, unique IDs, and static assets")


if __name__ == "__main__":
    main()
