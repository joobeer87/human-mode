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


def main() -> None:
    for name in ("index.html", "transit.html", "toy.html"):
        validate_html(ROOT / "static" / name)

    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    required = {
        "siteFrame", "adaptiveContent", "activateButton", "passportButton",
        "graphCanvas", "graphInspector", "studioContent", "verificationBadge",
        "showcaseButton", "demoDirector", "directorProgress", "stageCaption",
        "evidenceRibbon", "evidenceLabel", "modeTransition",
    }
    missing = [item for item in sorted(required) if f'id="{item}"' not in index]
    if missing:
        raise AssertionError(f"missing UI contract ids: {missing}")
    if 'class="sidebar"' in index:
        raise AssertionError("v0.3 must not regress to a permanent admin sidebar")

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

    for html_name in ("index.html", "transit.html", "toy.html"):
        text = (ROOT / "static" / html_name).read_text(encoding="utf-8")
        for asset in re.findall(r'(?:src|href)="/static/([^"?#]+)', text):
            if not (ROOT / "static" / asset).exists():
                raise AssertionError(f"missing static asset referenced by {html_name}: {asset}")

    print("PASS: UI structure, cinematic contracts, reduced-motion safeguards, unique IDs, and static assets")


if __name__ == "__main__":
    main()
