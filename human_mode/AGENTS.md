# Semantic Core Rules

These rules extend the root `AGENTS.md` for `human_mode/`.

- `LivePageSnapshot`, `LiveElement`, and result contracts remain strict. Unknown fields must fail validation.
- URL sanitization must remove credentials, query, and fragment before persistence or model use.
- Live adapters may infer a candidate graph but may never grant action authority.
- Stable source identity and explicit provenance are more important than polished wording.
- Run all semantic checks after any GPT wording pass.
- A verifier failure is a hard failure, not a warning.
- New node kinds, risk levels, or action types require schema regeneration and regression tests.
- Preserve deterministic fixture behavior unless the task explicitly changes it.
