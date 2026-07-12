from __future__ import annotations

import argparse
import fnmatch
import hashlib
import hmac
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Sequence


ROOT = Path(__file__).resolve().parents[1]
RECEIPT_PATH = "evidence/public_build_receipt.json"
VALIDATOR_PATH = "scripts/validate_publication.py"
DEFAULT_EVIDENCE_PATH = "evidence/live_adapter_smoke.json"
RECEIPT_SCHEMA = "human-mode.public-build-receipt.v2"
SUPPORTED_BLOB_MODES = {"100644", "100755", "120000"}


class PublicationError(RuntimeError):
    """A publication check failed without exposing matched private content."""


@dataclass(frozen=True)
class IndexEntry:
    mode: str
    oid: str
    stage: int
    path: str


@dataclass(frozen=True)
class Finding:
    path: str
    label: str


@dataclass(frozen=True)
class ScanResult:
    scanned: int
    findings: tuple[Finding, ...]


SECRET_PATTERNS = {
    "OpenAI-style secret": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "GitHub token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private key block": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
}

_POSIX_HOME_PATTERN = (
    r"(?<![A-Za-z0-9_])(?:/"
    + "home"
    + r"/|/"
    + "Users"
    + r"/)[^/\s\"'<>]+(?:/[^\s\"'<>]*)?"
)
_WINDOWS_PATH_PATTERN = (
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"
    r"[A-Za-z0-9._ -]{2,64}[\\/][A-Za-z0-9._ -]{1,64}"
    r"(?:[\\/][A-Za-z0-9._ -]{1,64})*"
)
_UNC_PATTERN = (
    r"(?<![\\A-Za-z0-9])\\\\"
    r"[A-Za-z0-9][A-Za-z0-9.$_-]{2,62}\\"
    r"[A-Za-z0-9$][A-Za-z0-9.$_-]{2,62}"
    r"(?=$|[\s\"'<>/\\])"
)

PRIVATE_METADATA_PATTERNS = {
    "build-container path": re.compile(re.escape("/mnt" + "/data"), re.IGNORECASE),
    "archive mount path": re.compile(re.escape("zip:" + "///"), re.IGNORECASE),
    "Windows absolute path": re.compile(_WINDOWS_PATH_PATTERN),
    "POSIX home path": re.compile(_POSIX_HOME_PATTERN),
    "UNC path": re.compile(_UNC_PATTERN),
    "operator identity": re.compile("jha" + "mel|joob" + "eer87", re.IGNORECASE),
    "private habitat identity": re.compile("xps" + "15", re.IGNORECASE),
    "private memory internals": re.compile("aurora" + "brain", re.IGNORECASE),
    "Aurora release archive": re.compile("aurora_os_" + "master_distribution", re.IGNORECASE),
}

PRIVATE_EVIDENCE_GLOBS = (
    "evidence/aurora_boot_status*.json",
    "evidence/capability_envelope*.json",
    "evidence/environment_fingerprint*.json",
    "evidence/file_hashes.sha256",
    "evidence/inherited_v0_3",
    "evidence/inherited_v0_3/*",
    "evidence/release_manifest*.json",
    "evidence/run_manifest*.json",
    "evidence/validation_*.txt",
    "evidence/validation_report*.json",
)


def _run_git(
    repo: Path,
    args: Sequence[str],
    *,
    input_bytes: bytes | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise PublicationError(f"Git command failed ({' '.join(args)}): {detail or 'no error text'}")
    return result


def parse_index(data: bytes) -> tuple[IndexEntry, ...]:
    """Parse the NUL-delimited output of ``git ls-files --stage -z``."""

    entries: list[IndexEntry] = []
    seen_paths: set[str] = set()
    for record in data.split(b"\0"):
        if not record:
            continue
        try:
            metadata, raw_path = record.split(b"\t", 1)
            mode_bytes, oid_bytes, stage_bytes = metadata.split(b" ", 2)
            mode = mode_bytes.decode("ascii")
            oid = oid_bytes.decode("ascii")
            stage = int(stage_bytes.decode("ascii"))
            path = raw_path.decode("utf-8", errors="surrogateescape")
        except (UnicodeDecodeError, ValueError) as exc:
            raise PublicationError("Malformed entry in Git index output") from exc

        if stage != 0:
            raise PublicationError(f"Unmerged Git index entry is not publishable: {path} (stage {stage})")
        if mode not in SUPPORTED_BLOB_MODES:
            raise PublicationError(f"Unsupported Git index mode {mode}: {path}")
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", oid):
            raise PublicationError(f"Malformed Git object ID in index: {path}")
        if not path or path in seen_paths:
            raise PublicationError("Git index contains an empty or duplicate path")
        seen_paths.add(path)
        entries.append(IndexEntry(mode=mode, oid=oid, stage=stage, path=path))

    if not entries:
        raise PublicationError("No stage-0 files found; stage the intended public repository before validation")
    return tuple(entries)


def indexed_entries(repo: Path = ROOT) -> tuple[IndexEntry, ...]:
    result = _run_git(repo, ["ls-files", "--stage", "-z"])
    return parse_index(result.stdout)


def read_index_blob(repo: Path, entry: IndexEntry) -> bytes:
    """Read the exact blob selected by the index, never the working-tree file."""

    return _run_git(repo, ["cat-file", "blob", entry.oid]).stdout


def path_policy_label(path: str) -> str | None:
    normalized = path.replace("\\", "/")
    lowered = normalized.casefold()
    parts = tuple(part.casefold() for part in PurePosixPath(normalized).parts)
    if ".aurora-local" in parts:
        return "private control-plane path"

    filename = parts[-1] if parts else ""
    if filename == ".env" or (filename.startswith(".env.") and filename != ".env.example"):
        return "environment file"

    for pattern in PRIVATE_EVIDENCE_GLOBS:
        if fnmatch.fnmatchcase(lowered, pattern.casefold()):
            return "private evidence path"
    return None


def scan_index(repo: Path = ROOT) -> ScanResult:
    findings: list[Finding] = []
    entries = indexed_entries(repo)
    patterns = {**SECRET_PATTERNS, **PRIVATE_METADATA_PATTERNS}
    for entry in entries:
        path_label = path_policy_label(entry.path)
        if path_label is not None:
            findings.append(Finding(path=entry.path, label=path_label))

        text = read_index_blob(repo, entry).decode("utf-8", errors="ignore")
        for label, pattern in patterns.items():
            if pattern.search(text):
                findings.append(Finding(path=entry.path, label=label))
    return ScanResult(scanned=len(entries), findings=tuple(findings))


def require_clean_scan(result: ScanResult) -> None:
    if not result.findings:
        return
    safe_findings = sorted({f"{finding.path}: {finding.label}" for finding in result.findings})
    raise PublicationError("Public-repository scan failed:\n- " + "\n- ".join(safe_findings))


def require_clean_repository(repo: Path) -> None:
    status = _run_git(repo, ["status", "--porcelain=v1", "-z", "--untracked-files=all"]).stdout
    if status:
        raise PublicationError("Release verification requires a clean Git index and working tree")


def _object_format(repo: Path) -> str:
    value = _run_git(repo, ["rev-parse", "--show-object-format"]).stdout.decode("ascii").strip()
    if value not in {"sha1", "sha256"}:
        raise PublicationError(f"Unsupported Git object format: {value or 'unknown'}")
    return value


def _full_oid(repo: Path, revision: str, object_type: str) -> str:
    oid = _run_git(repo, ["rev-parse", "--verify", f"{revision}^{{{object_type}}}"]).stdout.decode("ascii").strip()
    expected_length = 40 if _object_format(repo) == "sha1" else 64
    if not re.fullmatch(rf"[0-9a-f]{{{expected_length}}}", oid):
        raise PublicationError(f"Git returned a malformed {object_type} object ID")
    return oid


def _source_blob(repo: Path, commit: str, path: str) -> bytes:
    object_spec = f"{commit}:{path}"
    object_type = _run_git(repo, ["cat-file", "-t", object_spec]).stdout.decode("ascii").strip()
    if object_type != "blob":
        raise PublicationError(f"Receipt path is not a source-commit blob: {path}")
    return _run_git(repo, ["cat-file", "blob", object_spec]).stdout


def _blob_sha256(repo: Path, commit: str, path: str) -> str:
    return hashlib.sha256(_source_blob(repo, commit, path)).hexdigest()


def _validate_receipt_path(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise PublicationError(f"Receipt {field} must be a non-empty path")
    parsed = PurePosixPath(value)
    if "\\" in value or value.startswith("/") or parsed.is_absolute() or parsed.as_posix() != value:
        raise PublicationError(f"Receipt {field} must be a normalized repository-relative path")
    if any(part in {"", ".", ".."} for part in parsed.parts):
        raise PublicationError(f"Receipt {field} must be a normalized repository-relative path")
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", value):
        raise PublicationError(f"Receipt {field} contains unsupported path characters")
    return value


def _validate_timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise PublicationError(f"Receipt {field} must be an ISO-8601 UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise PublicationError(f"Receipt {field} must be an ISO-8601 UTC timestamp") from exc
    if parsed.tzinfo != timezone.utc:
        raise PublicationError(f"Receipt {field} must use UTC")
    return parsed


def _require_mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PublicationError(f"Receipt {field} must be an object")
    return value


def _require_exact_keys(value: dict[str, Any], expected: set[str], field: str) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        details: list[str] = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if unexpected:
            details.append("unexpected " + ", ".join(unexpected))
        raise PublicationError(f"Receipt {field} has invalid keys ({'; '.join(details)})")


def _require_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PublicationError(f"Receipt {field} must be a non-empty string")
    return value


def _verify_artifact_list(
    repo: Path,
    commit: str,
    value: Any,
    field: str,
    required_path: str,
) -> None:
    if not isinstance(value, list) or not value:
        raise PublicationError(f"Receipt {field} must be a non-empty list")
    seen: set[str] = set()
    for index, raw_item in enumerate(value):
        item = _require_mapping(raw_item, f"{field}[{index}]")
        _require_exact_keys(item, {"path", "sha256"}, f"{field}[{index}]")
        path = _validate_receipt_path(item.get("path"), f"{field}[{index}].path")
        digest = item.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PublicationError(f"Receipt {field}[{index}].sha256 must be a full lowercase SHA-256")
        if path in seen:
            raise PublicationError(f"Receipt {field} contains a duplicate path: {path}")
        seen.add(path)
        actual = _blob_sha256(repo, commit, path)
        if not hmac.compare_digest(actual, digest):
            raise PublicationError(f"Receipt hash does not match source-commit blob: {path}")
    if required_path not in seen:
        raise PublicationError(f"Receipt {field} must include {required_path}")


def _load_head_receipt(repo: Path, receipt_path: str) -> dict[str, Any]:
    path = _validate_receipt_path(receipt_path, "path")
    raw = _run_git(repo, ["show", f"HEAD:{path}"]).stdout
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PublicationError("Public build receipt is not valid UTF-8 JSON") from exc
    return _require_mapping(value, "root")


def verify_receipt(repo: Path = ROOT, receipt_path: str = RECEIPT_PATH) -> dict[str, Any]:
    """Verify a clean receipt-only attestation commit against its direct source parent."""

    require_clean_repository(repo)
    normalized_receipt_path = _validate_receipt_path(receipt_path, "path")
    receipt = _load_head_receipt(repo, normalized_receipt_path)
    _require_exact_keys(
        receipt,
        {
            "schema_version",
            "product",
            "version",
            "source_revision",
            "validation_run",
            "validators",
            "evidence",
        },
        "root",
    )
    if receipt.get("schema_version") != RECEIPT_SCHEMA:
        raise PublicationError(f"Receipt schema_version must be {RECEIPT_SCHEMA}")
    if receipt.get("product") != "Human Mode":
        raise PublicationError("Receipt product must be Human Mode")
    _require_string(receipt.get("version"), "version")

    source = _require_mapping(receipt.get("source_revision"), "source_revision")
    _require_exact_keys(source, {"commit", "tree", "repository_state"}, "source_revision")
    commit = _require_string(source.get("commit"), "source_revision.commit")
    tree = _require_string(source.get("tree"), "source_revision.tree")
    if source.get("repository_state") != "clean":
        raise PublicationError("Receipt source_revision.repository_state must be clean")

    resolved_commit = _full_oid(repo, commit, "commit")
    if commit != resolved_commit:
        raise PublicationError("Receipt source commit must be the exact full object ID")
    resolved_tree = _full_oid(repo, commit, "tree")
    if tree != resolved_tree:
        raise PublicationError("Receipt source tree does not match the source commit")

    head = _full_oid(repo, "HEAD", "commit")
    if commit == head:
        raise PublicationError("Receipt must be committed in a separate attestation commit")
    ancestry = _run_git(repo, ["merge-base", "--is-ancestor", commit, head], check=False)
    if ancestry.returncode != 0:
        raise PublicationError("Receipt source commit is not an ancestor of HEAD")
    parent_line = _run_git(repo, ["rev-list", "--parents", "-n", "1", head]).stdout.decode("ascii").split()
    if len(parent_line) != 2 or parent_line[1] != commit:
        raise PublicationError("HEAD must be a single-parent attestation commit directly after the source commit")

    changed_raw = _run_git(repo, ["diff", "--name-only", "--no-renames", "-z", commit, head]).stdout
    changed = {
        item.decode("utf-8", errors="surrogateescape")
        for item in changed_raw.split(b"\0")
        if item
    }
    if changed != {normalized_receipt_path}:
        raise PublicationError("Only the public build receipt may differ in the attestation commit")

    run = _require_mapping(receipt.get("validation_run"), "validation_run")
    _require_exact_keys(run, {"started_at", "completed_at", "command", "status"}, "validation_run")
    started = _validate_timestamp(run.get("started_at"), "validation_run.started_at")
    completed = _validate_timestamp(run.get("completed_at"), "validation_run.completed_at")
    if completed < started:
        raise PublicationError("Receipt validation_run.completed_at precedes started_at")
    _require_string(run.get("command"), "validation_run.command")
    if run.get("status") != "pass":
        raise PublicationError("Receipt validation_run.status must be pass")

    _verify_artifact_list(repo, commit, receipt.get("validators"), "validators", VALIDATOR_PATH)
    _verify_artifact_list(repo, commit, receipt.get("evidence"), "evidence", DEFAULT_EVIDENCE_PATH)
    return receipt


def _format_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def create_receipt(
    repo: Path = ROOT,
    *,
    receipt_path: str = RECEIPT_PATH,
    version: str = "0.4.0",
    validation_command: str = "python scripts/validate_publication.py",
    started_at: str | None = None,
    completed_at: str | None = None,
    validator_paths: Sequence[str] = (VALIDATOR_PATH,),
    evidence_paths: Sequence[str] = (DEFAULT_EVIDENCE_PATH,),
) -> dict[str, Any]:
    """Create a v2 receipt from a clean source commit, ready for an attestation commit."""

    require_clean_repository(repo)
    require_clean_scan(scan_index(repo))
    commit = _full_oid(repo, "HEAD", "commit")
    tree = _full_oid(repo, "HEAD", "tree")
    _require_string(version, "version")
    _require_string(validation_command, "validation command")

    now = _format_timestamp(datetime.now(timezone.utc))
    start_text = started_at or now
    complete_text = completed_at or start_text
    start = _validate_timestamp(start_text, "validation_run.started_at")
    complete = _validate_timestamp(complete_text, "validation_run.completed_at")
    if complete < start:
        raise PublicationError("Receipt validation_run.completed_at precedes started_at")

    def artifact_rows(paths: Sequence[str], field: str) -> list[dict[str, str]]:
        if not paths:
            raise PublicationError(f"Receipt {field} cannot be empty")
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        for index, raw_path in enumerate(paths):
            path = _validate_receipt_path(raw_path, f"{field}[{index}]")
            if path in seen:
                raise PublicationError(f"Receipt {field} contains a duplicate path: {path}")
            seen.add(path)
            rows.append({"path": path, "sha256": _blob_sha256(repo, commit, path)})
        return rows

    validators = artifact_rows(validator_paths, "validators")
    evidence = artifact_rows(evidence_paths, "evidence")
    if VALIDATOR_PATH not in {item["path"] for item in validators}:
        raise PublicationError(f"Receipt validators must include {VALIDATOR_PATH}")
    if DEFAULT_EVIDENCE_PATH not in {item["path"] for item in evidence}:
        raise PublicationError(f"Receipt evidence must include {DEFAULT_EVIDENCE_PATH}")

    receipt: dict[str, Any] = {
        "schema_version": RECEIPT_SCHEMA,
        "product": "Human Mode",
        "version": version,
        "source_revision": {
            "commit": commit,
            "tree": tree,
            "repository_state": "clean",
        },
        "validation_run": {
            "started_at": start_text,
            "completed_at": complete_text,
            "command": validation_command,
            "status": "pass",
        },
        "validators": validators,
        "evidence": evidence,
    }

    relative = _validate_receipt_path(receipt_path, "path")
    destination = repo / Path(*PurePosixPath(relative).parts)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    return receipt


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate the exact Git index selected for publication")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--create-receipt", action="store_true", help="write a v2 receipt from a clean HEAD")
    action.add_argument("--verify-receipt", action="store_true", help="verify a committed v2 receipt")
    parser.add_argument("--receipt", default=RECEIPT_PATH, help="repository-relative receipt path")
    parser.add_argument("--version", default="0.4.0", help="product version for receipt creation")
    parser.add_argument(
        "--validation-command",
        default="python scripts/validate_publication.py",
        help="passing validation command recorded by receipt creation",
    )
    parser.add_argument("--started-at", help="validation start timestamp in ISO-8601 UTC form")
    parser.add_argument("--completed-at", help="validation completion timestamp in ISO-8601 UTC form")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    scan = scan_index(ROOT)
    require_clean_scan(scan)
    if args.create_receipt:
        receipt = create_receipt(
            ROOT,
            receipt_path=args.receipt,
            version=args.version,
            validation_command=args.validation_command,
            started_at=args.started_at,
            completed_at=args.completed_at,
        )
        print(
            f"PASS: scanned {scan.scanned} indexed blobs and wrote {args.receipt} "
            f"for source {receipt['source_revision']['commit']}"
        )
        return
    if args.verify_receipt:
        receipt = verify_receipt(ROOT, args.receipt)
        print(
            f"PASS: scanned {scan.scanned} indexed blobs and verified receipt for "
            f"source {receipt['source_revision']['commit']}"
        )
        return
    print(
        f"PASS: {scan.scanned} indexed blobs contain no secret patterns, "
        "private paths, or private habitat metadata"
    )


if __name__ == "__main__":
    try:
        main()
    except PublicationError as exc:
        raise SystemExit(str(exc)) from exc
