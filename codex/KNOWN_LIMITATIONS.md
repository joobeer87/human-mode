# Known Limitations

1. **True-extension proof remains scoped.** HM-041 passed with the unpacked MV3 package in a fresh Windows Playwright Chromium profile against a mapped synthetic non-local origin. Toolbar, permission, highlight, and removal were operator gestures while the runner asserted the sanitized origin, payload privacy, read-only result, visible highlight, and cleanup. This is not a fully unattended browser-chrome test or evidence of arbitrary public-site reliability. See `evidence/extension_e2e.json`.
2. **DOM-first capture.** The adapter uses accessible labels available through DOM APIs. It does not yet fuse a browser accessibility-tree snapshot or rendered screenshot.
3. **Element-level decisions.** Radio groups are currently represented as individual controls rather than one semantic group.
4. **Capture IDs are not yet stable across sessions.** Graph identity is stable per source URL and goal, but source-node IDs can depend on current element IDs/order.
5. **Candidate semantics only.** Without a validated partner manifest, live graphs are inferred and may be wrong.
6. **No arbitrary-web reliability claim.** Shadow DOM, cross-origin iframes, SPAs, dynamic validation, duplicate IDs, and hostile markup need adversarial coverage.
7. **Optional GPT-5.6 path not live-smoke-tested.** The wording-only integration now rejects technical language, long wording, unexpected fields, and false action claims, but no external API key was authorized in this run.
8. **No real action execution.** This is intentional. Click, fill, submit, payment, purchase, deletion, and communication remain absent.
9. **No effectiveness claim.** ClearStep requires co-design and validation with adults from the intended community.
10. **Synthetic evidence.** Services, identities, products, metrics, and outcomes are fictional.
11. **Release evidence requires a two-commit workflow.** Generated files are reproducible and the publication scan reads exact Git index blobs, but a release is not attested until a clean source commit is followed by a receipt-only commit and `--verify-receipt` passes. Any later source change requires a new source commit, full validation, and receipt.
12. **Build Week rules are not posted yet.** As of July 12, the official rules page has not published the final eligibility, track, or submission conditions. Refresh it on July 13 before making competition claims.
13. **PicturePath is a concept preview, not a child-tested experience.** HM-052 now separates adult setup, the child-facing choices, and same-device adult review while keeping purchase blocked. The wording, pictures, narration, rules, and handoff still need co-design and observed usability testing with children and caregivers before any child-readiness claim.
14. **Narration voice quality depends on the browser and operating system.** The guided demo and Read control retain complete visible captions and a silent fallback, but browser-provided voices can differ across machines.
