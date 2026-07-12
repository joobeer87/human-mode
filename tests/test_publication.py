from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from scripts import validate_publication as publication


FIXED_TIME = "2026-07-12T12:00:00Z"


def git(
    repo: Path,
    *args: str,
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
        raise AssertionError(result.stderr.decode("utf-8", errors="replace"))
    return result


def write(repo: Path, relative: str, content: str) -> Path:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()


@pytest.fixture
def public_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Publication Tests")
    git(repo, "config", "user.email", "publication-tests@example.invalid")
    write(repo, "README.md", "Public fixture\n")
    write(repo, publication.VALIDATOR_PATH, "print('validator fixture')\n")
    write(repo, publication.DEFAULT_EVIDENCE_PATH, '{"status":"pass"}\n')
    commit_all(repo, "source")
    return repo


def finding_labels(repo: Path) -> set[tuple[str, str]]:
    return {(finding.path, finding.label) for finding in publication.scan_index(repo).findings}


def attest(repo: Path) -> dict[str, object]:
    receipt = publication.create_receipt(
        repo,
        started_at=FIXED_TIME,
        completed_at=FIXED_TIME,
        validation_command="python scripts/validate_publication.py",
    )
    commit_all(repo, "public build receipt")
    return receipt


def rewrite_receipt(repo: Path, transform: object) -> None:
    path = repo / publication.RECEIPT_PATH
    receipt = json.loads(path.read_text(encoding="utf-8"))
    assert callable(transform)
    transform(receipt)
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def test_scan_reads_staged_blob_not_worktree(public_repo: Path) -> None:
    secret = "sk-" + "A" * 24
    path = write(public_repo, "config.note", "safe staged text\n")
    git(public_repo, "add", "config.note")
    path.write_text(f"working tree only: {secret}\n", encoding="utf-8")

    result = publication.scan_index(public_repo)

    assert not result.findings


def test_scan_rejects_staged_secret_without_echoing_it(public_repo: Path) -> None:
    secret = "sk-" + "B" * 24
    path = write(public_repo, "config.note", f"staged: {secret}\n")
    git(public_repo, "add", "config.note")
    path.write_text("safe working tree replacement\n", encoding="utf-8")

    result = publication.scan_index(public_repo)
    with pytest.raises(publication.PublicationError) as exc_info:
        publication.require_clean_scan(result)

    assert ("config.note", "OpenAI-style secret") in finding_labels(public_repo)
    assert secret not in str(exc_info.value)


@pytest.mark.parametrize("relative", ["asset.svg", "payload.unknown-suffix"])
def test_scan_checks_all_indexed_blob_suffixes(public_repo: Path, relative: str) -> None:
    key = "AKIA" + "A" * 16
    write(public_repo, relative, f"<data>{key}</data>\n")
    git(public_repo, "add", relative)

    assert (relative, "AWS access key") in finding_labels(public_repo)


@pytest.mark.parametrize(
    "relative",
    [
        ".aurora-local/state.json",
        "nested/.AURORA-LOCAL/state.json",
        ".env",
        ".ENV.production",
        "evidence/validation_report_private.json",
        "evidence/inherited_v0_3/raw.json",
    ],
)
def test_scan_rejects_private_index_paths(public_repo: Path, relative: str) -> None:
    write(public_repo, relative, "otherwise safe\n")
    git(public_repo, "add", "-f", relative)

    assert any(path == relative for path, _label in finding_labels(public_repo))


def test_env_example_is_allowed(public_repo: Path) -> None:
    write(public_repo, ".env.example", "OPTIONAL_SETTING=\n")
    git(public_repo, "add", "-f", ".env.example")

    assert not publication.scan_index(public_repo).findings


@pytest.mark.parametrize(
    ("private_text", "label"),
    [
        ("/" + "home" + "/alice/project/file.txt", "POSIX home path"),
        ("/" + "Users" + "/alice/project/file.txt", "POSIX home path"),
        ("C" + ":" + "\\" + "Users" + "\\" + "alice" + "\\" + "project", "Windows absolute path"),
        ("\\" * 2 + "server" + "\\" + "share" + "\\" + "file.txt", "UNC path"),
    ],
)
def test_scan_rejects_posix_home_and_unc_paths(
    public_repo: Path,
    private_text: str,
    label: str,
) -> None:
    write(public_repo, "metadata.record", private_text + "\n")
    git(public_repo, "add", "metadata.record")

    result = publication.scan_index(public_repo)
    with pytest.raises(publication.PublicationError) as exc_info:
        publication.require_clean_scan(result)

    assert ("metadata.record", label) in finding_labels(public_repo)
    assert private_text not in str(exc_info.value)


def test_scan_supports_symlink_blob_mode(public_repo: Path) -> None:
    oid = git(public_repo, "hash-object", "-w", "--stdin", input_bytes=b"relative/target\n").stdout.decode(
        "ascii"
    ).strip()
    index_record = f"120000 {oid} 0\tlink-to-public-file\n".encode("ascii")
    git(public_repo, "update-index", "--index-info", input_bytes=index_record)

    entries = publication.indexed_entries(public_repo)

    assert any(entry.mode == "120000" and entry.path == "link-to-public-file" for entry in entries)
    assert not publication.scan_index(public_repo).findings


def test_scan_fails_closed_on_unmerged_index(public_repo: Path) -> None:
    oid = git(public_repo, "hash-object", "-w", "--stdin", input_bytes=b"conflict\n").stdout.decode(
        "ascii"
    ).strip()
    records = f"100644 {oid} 1\tconflict.txt\n100644 {oid} 2\tconflict.txt\n".encode("ascii")
    git(public_repo, "update-index", "--index-info", input_bytes=records)

    with pytest.raises(publication.PublicationError, match="Unmerged Git index entry"):
        publication.indexed_entries(public_repo)


def test_scan_fails_closed_on_gitlink(public_repo: Path) -> None:
    head = git(public_repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
    record = f"160000 {head} 0\texternal-project\n".encode("ascii")
    git(public_repo, "update-index", "--index-info", input_bytes=record)

    with pytest.raises(publication.PublicationError, match="Unsupported Git index mode 160000"):
        publication.indexed_entries(public_repo)


def test_valid_two_commit_receipt(public_repo: Path) -> None:
    source = git(public_repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
    receipt = attest(public_repo)

    verified = publication.verify_receipt(public_repo)

    assert verified == receipt
    assert verified["source_revision"]["commit"] == source  # type: ignore[index]
    assert b"\r\n" not in (public_repo / publication.RECEIPT_PATH).read_bytes()


def test_receipt_rejects_later_code_commit(public_repo: Path) -> None:
    attest(public_repo)
    write(public_repo, "README.md", "Changed after attestation\n")
    commit_all(public_repo, "later code")

    with pytest.raises(publication.PublicationError, match="directly after the source commit"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_non_receipt_file_in_attestation_commit(public_repo: Path) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)
    write(public_repo, "extra.txt", "not part of a receipt-only commit\n")
    commit_all(public_repo, "receipt and extra file")

    with pytest.raises(publication.PublicationError, match="Only the public build receipt"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_wrong_source_tree(public_repo: Path) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)

    def wrong_tree(receipt: dict[str, object]) -> None:
        source = receipt["source_revision"]
        assert isinstance(source, dict)
        source["tree"] = "0" * 40

    rewrite_receipt(public_repo, wrong_tree)
    commit_all(public_repo, "wrong tree receipt")

    with pytest.raises(publication.PublicationError, match="source tree does not match"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_wrong_source_blob_hash(public_repo: Path) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)

    def wrong_hash(receipt: dict[str, object]) -> None:
        validators = receipt["validators"]
        assert isinstance(validators, list)
        assert isinstance(validators[0], dict)
        validators[0]["sha256"] = "0" * 64

    rewrite_receipt(public_repo, wrong_hash)
    commit_all(public_repo, "wrong hash receipt")

    with pytest.raises(publication.PublicationError, match="hash does not match"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_abbreviated_source_commit(public_repo: Path) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)

    def abbreviate(receipt: dict[str, object]) -> None:
        source = receipt["source_revision"]
        assert isinstance(source, dict)
        commit = source["commit"]
        assert isinstance(commit, str)
        source["commit"] = commit[:12]

    rewrite_receipt(public_repo, abbreviate)
    commit_all(public_repo, "abbreviated source receipt")

    with pytest.raises(publication.PublicationError, match="exact full object ID"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_dirty_final_state(public_repo: Path) -> None:
    attest(public_repo)
    write(public_repo, "README.md", "dirty after receipt\n")

    with pytest.raises(publication.PublicationError, match="clean Git index and working tree"):
        publication.verify_receipt(public_repo)


def test_receipt_rejects_malformed_json(public_repo: Path) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)
    (public_repo / publication.RECEIPT_PATH).write_text("{not json}\n", encoding="utf-8")
    commit_all(public_repo, "malformed receipt")

    with pytest.raises(publication.PublicationError, match="not valid UTF-8 JSON"):
        publication.verify_receipt(public_repo)


@pytest.mark.parametrize("location", ["root", "source_revision", "validation_run", "validators"])
def test_receipt_rejects_unknown_fields(public_repo: Path, location: str) -> None:
    publication.create_receipt(public_repo, started_at=FIXED_TIME, completed_at=FIXED_TIME)

    def add_unknown(receipt: dict[str, object]) -> None:
        if location == "root":
            receipt["ignored_extra"] = True
            return
        target = receipt[location]
        if location == "validators":
            assert isinstance(target, list)
            target = target[0]
        assert isinstance(target, dict)
        target["ignored_extra"] = True

    rewrite_receipt(public_repo, add_unknown)
    commit_all(public_repo, f"receipt with extra {location} field")

    with pytest.raises(publication.PublicationError, match="unexpected ignored_extra"):
        publication.verify_receipt(public_repo)
