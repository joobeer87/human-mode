# Pull Request Checklist

- [ ] One task ID named in title and description.
- [ ] Diff is limited to declared `allowed_paths` or deviations are approved.
- [ ] No field-value, credential, storage, history, query, or fragment capture.
- [ ] No new live action authority.
- [ ] No broader extension permissions or global content script.
- [ ] Source identity, required state, optional state, and consequences preserved.
- [ ] GPT output, if used, is wording-only and re-verified.
- [ ] Generated files came from generators.
- [ ] `bash .codex/validate_fast.sh` passed.
- [ ] Browser context accurately labeled: true extension or harness.
- [ ] Evidence and `codex/CURRENT_STATE.json` updated.
- [ ] `codex/TASK_BOARD.md` matches task status and order in `TASK_BOARD.json`.
- [ ] Rollback instructions included.
