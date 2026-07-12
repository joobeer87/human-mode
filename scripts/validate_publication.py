from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {
    "",
    ".css",
    ".html",
    ".js",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}

SECRET_PATTERNS = {
    "OpenAI-style secret": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "GitHub token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private key block": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
}

PRIVATE_METADATA_PATTERNS = {
    "build-container path": re.compile(re.escape("/mnt" + "/data"), re.IGNORECASE),
    "archive mount path": re.compile(re.escape("zip:" + "///"), re.IGNORECASE),
    "Windows absolute path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"),
    "operator identity": re.compile("jha" + "mel|joob" + "eer87", re.IGNORECASE),
    "private habitat identity": re.compile("xps" + "15", re.IGNORECASE),
    "private memory internals": re.compile("aurora" + "brain", re.IGNORECASE),
    "Aurora release archive": re.compile("aurora_os_" + "master_distribution", re.IGNORECASE),
}


def public_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    names = [name for name in result.stdout.decode("utf-8").split("\0") if name]
    if not names:
        raise AssertionError("No tracked or staged files found; stage the intended public repository before validation")
    return [ROOT / name for name in names]


def main() -> None:
    findings: list[str] = []
    scanned = 0
    for path in public_files():
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        scanned += 1
        text = path.read_text(encoding="utf-8", errors="ignore")
        relative = path.relative_to(ROOT).as_posix()
        for label, pattern in {**SECRET_PATTERNS, **PRIVATE_METADATA_PATTERNS}.items():
            if pattern.search(text):
                findings.append(f"{relative}: {label}")

    if findings:
        raise AssertionError("Public-repository scan failed:\n- " + "\n- ".join(sorted(findings)))
    print(f"PASS: {scanned} tracked text files contain no secret patterns, private paths, or private habitat metadata")


if __name__ == "__main__":
    main()
