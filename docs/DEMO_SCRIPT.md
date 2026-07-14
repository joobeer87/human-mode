# Human Mode Build Week Demo — 90 seconds

The in-product **Demo Director** implements this sequence. At normal speed, the 12 scenes total exactly 90 seconds.

## 0:00–0:08 — The barrier

Show the original transit-renewal portal.

> The web still expects every person to adapt to the same interface.

The website is realistic rather than deliberately absurd: dense instructions, unfamiliar labels, an optional field, a document, and a consequential submission.

## 0:08–0:16 — Compile the task

Activate **Human Mode → ClearStep**.

The visible compiler runs four stages:

1. map goal and decisions;
2. connect source evidence;
3. lock optional fields and consequences;
4. render for ClearStep.

> Human Mode rebuilds the path—not the task.

## 0:16–0:23 — One decision, one source

The user sees one card-number decision. The corresponding card illustration and source field light up on the original portal.

> Every adapted control remains connected to visible evidence.

## 0:23–0:30 — Preserve meaning

Move to eligibility. Show the evidence ribbon and semantic-verification state.

> Required, optional, and consequential cannot silently change during adaptation.

## 0:30–0:38 — Ask someone you trust

Open **Ask someone** on the document-date step.

Show the 30-minute local preview for one question. Explain that it stays on this device and does not contact anyone.

> You can preview help for one question without sending the application or contacting anyone.

## 0:38–0:46 — Final review

Open the final review. Show exact values, omitted optional phone, disclosures, and consequence.

> Wording can make the plan clearer. Fixed product rules keep this demo from sending anything.

## 0:46–0:54 — Another useful view

Keep the transit task open and switch to **Trust**.

> The same task can show what is required, what is optional, and what happens next.

## 0:54–1:02 — Required or optional

Show that the transit card number, proof, and start date are required while the phone number remains optional.

## 1:02–1:09 — What happens next

Show what the real task would send and that this demo sends nothing.

> A clearer view cannot quietly add a requirement or send information.

## 1:09–1:16 — Task details

Open Task details and select the transit submission step.

Show where the step came from, what must happen first, what the real task would share, and whether it can be undone.

## 1:16–1:23 — Website flywheel

Open Human Mode Studio.

Show the made-up website report and the sample task guide. Say clearly that no activity was collected to make the numbers.

> This demo shows the kind of group report a website team could use. Its numbers are invented and nothing was collected or sent.

## 1:23–1:30 — Thesis

End on the platform page.

> Responsive design taught websites to adapt to screens. Human Mode teaches websites to adapt to people.

Final line:

> **One task. A view that works better for you. A clearer way through the web.**

## Recording notes

- Use the built-in Demo Director at normal speed for the final capture.
- Record at 1920×1080 or 1600×900.
- Keep cursor motion minimal; the product supplies spotlight and narration choreography.
- Record voiceover separately so pauses can be tightened without altering the product sequence.
- No real child account, marketplace account, address, payment method, or public-service submission should appear.

## Optional PicturePath concept review — outside the primary judge sequence

Use this only when there is time to explain its limits:

1. Choose **Toy request** and open **Adult setup**.
2. State that PicturePath is a concept that still needs testing with children.
3. Let the adult choose a trusted grown-up role and one simple toy rule.
4. Start the separate child preview. Show two or three large picture choices and use an inline **Hear it** button.
5. Point to the persistent rule: **Ask only — this cannot buy.**
6. Make one choice and use the short **Ask your grown-up** confirmation.
7. Return to the adult-only review on the same device.

Nothing is sent or bought. Do not use real child data.

---

## v0.4 public-page insert — 42 seconds

The Bank of Canada currency converter is currently a **migration-pending** supported page. Use it only to review the read-only pilot with the label **Untested page — draft to check**. Do not show a dated **Tested** label until a current profile-aware preflight and true unpacked-extension journey have passed. Exchange rates shown by the page are indicative. Human Mode is not approved, affiliated with, or endorsed by the Bank of Canada.

`evidence/approved_live_extension_e2e.json` is retained historical evidence for the earlier choreography. It does not verify the richer supported-site profile or the current extension source. `python scripts/approved_live_extension_e2e.py --check-evidence` checks that historical file only; it does not renew the current profile.

Before the recording, install the unpacked extension in the Chrome profile that will be shown. Opening the local demo does not install it. Open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked**, select `browser_extension/`, then use Chrome's Extensions menu to pin Human Mode. These are visible reviewer actions; do not replace them with command-line extension-loading flags.

1. **Public page, 0–5 s:** open `https://www.bankofcanada.ca/rates/exchange/currency-converter/`. Do not type, change a field, or press **Convert**.
2. **User launch, 5–10 s:** open Human Mode from the browser toolbar. Say: “Human Mode belongs to the person using the browser.”
3. **Exact permission, 10–17 s:** press **Make my view**. Pause on the browser request and verify it names `www.bankofcanada.ca` and no other website; then allow it.
4. **Make the view, 17–24 s:** show Find, Match, Check, Show and the label **Untested page — draft to check**. Explain that the migrated page check is not yet current verification.
5. **Proof, 24–31 s:** show the page-check summary, **0 field values read**, and **0 website actions used**.
6. **Original page, 31–36 s:** on the **To** field card, select **Show on original page** once to show that exact page match, then remove the highlight.
7. **Same task, another view, 36–42 s:** choose **Trust**, then press **Make my view** again without leaving or changing the source page.

On-screen truth line:

> Human Mode read visible text and labels in one part of the page. It read 0 field values and used 0 website actions. This remains a draft to check.

### Recording guardrails

- Treat `evidence/approved_live_demo_preflight.json` as historical count-only evidence. It keeps public URLs, status codes, counts, browser version, and time only; it stores no page HTML, labels, field values, or screenshots. It does not renew the current richer profile.
- Do not record a dated **Tested** claim while the profile is `migration-pending`. A future renewal must verify the exact profile, current extension source, and current browser journey before changing the profile to `verified`.
- Stop if the final origin or exact page changes, the page no longer yields one clear task, an expected public label is missing, a sensitive control appears, the Terms or robots checks do not return a successful status, or robots.txt does not allow the exact converter path.
- Use only the **To** field card for source highlighting. Do not highlight or press **Convert**.
- Do not type in the converter, change currency or date controls, or imply that Human Mode produced or verified an exchange rate.
- Do not call this an approved integration, partnership, accessibility result, or proof that Human Mode works on arbitrary websites.

### Fallback

Run the local app and open `/demo/live`. Call it a **Made-up example — draft to check**. Use the same toolbar → exact-origin permission → side panel → page reading → clearer view → source highlight sequence.

The Library of Congress catalog is not an active automated fallback: its catalog landing path did not expose a clear robots policy, while the separate search host disallows automated access. Do not run the preflight there. If the Bank of Canada page drifts or the network is unreliable, use the made-up fallback. A clear made-up proof is better than an unsafe or misleading public-page claim.
