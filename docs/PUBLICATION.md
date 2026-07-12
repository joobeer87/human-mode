# Public release evidence

Human Mode uses two commits for a public release:

1. A **source commit** contains the product, validators, tests, and stable generated files.
2. A following **attestation commit** changes only `evidence/public_build_receipt.json`.

This avoids claiming that a commit can contain its own hash. The receipt names the exact source commit and tree, then records hashes of the publication validator and tracked browser evidence from that source commit.

## Source commit

Stage the exact files intended for publication. The scan reads Git index blobs, not working-tree substitutes.

```powershell
python scripts/generate_artifacts.py --check
python scripts/validate_publication.py
.\.codex\validate_fast.ps1
git diff --cached --check
git commit -m "Prepare Human Mode release source"
```

The source commit must be clean before validation begins.

## Full validation and receipt

Record the full validation window, run the check from the clean source commit, and create the receipt before making any other change.

```powershell
$started = Get-Date -AsUTC -Format "yyyy-MM-ddTHH:mm:ssZ"
.\.codex\validate_full.ps1
$completed = Get-Date -AsUTC -Format "yyyy-MM-ddTHH:mm:ssZ"

python scripts/validate_publication.py --create-receipt `
  --validation-command ".\\.codex\\validate_full.ps1" `
  --started-at $started `
  --completed-at $completed
```

Now commit only the receipt:

```powershell
git add evidence/public_build_receipt.json
git diff --cached --name-only
git commit -m "Attest Human Mode public build"
python scripts/validate_publication.py --verify-receipt
```

The final command requires a clean repository and fails unless the attestation commit is the direct child of the named source commit and changes only the receipt.

## When source changes

Any product, validator, test, documentation, or evidence change after the source commit invalidates the attestation. Make a new source commit, rerun full validation, and create a new receipt. Never edit the receipt by hand.
