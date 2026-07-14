# Live Adapter Privacy and Authority Model

## Capture boundary

Before Chrome asks for website access, the side panel validates an exact HTTP `127.0.0.1` or `localhost` service root and performs a fresh three-step check on every **Make my view** action: service health, exact capability negotiation, then retrieval and validation of the supported-site profile registry. Negotiated versions cover the API, adapter, snapshot, result, and profile-list contracts, and capabilities must declare zero website action authority. These requests contain no page URL, label, text, selector, value, or browsing information. Health, capability, profile, and compile fetches use redirect-error mode, so a redirect cannot silently move a request to another address. Offline, malformed, mismatched, remote, authority-bearing, redirected, or invalid-profile services stop before permission, script injection, capture, or compilation.

The profile registry has strict server-side file and total-size limits and a separate 320 KiB client response ceiling. The panel rejects an excessive `Content-Length` and also counts streamed bytes so a missing or false header cannot bypass the ceiling. It decodes strict UTF-8 JSON, rejects unknown or missing fields, unsupported schema or verifier versions, duplicate profile IDs or exact targets, and incoherent provenance. Raw registry bytes and parser errors are never displayed. A malformed registry is an incompatible-runtime failure, not an empty registry, and stale profile state is cleared before every fresh check.

After permission and injection, the side-effect-free `HM_STATUS_V2` check must confirm `human-mode-content/2` before `HM_CAPTURE_PAGE_V2` is sent. Version 1 message names are not accepted, so a stale injected listener cannot answer a current capture request. `HM_VERIFY_PROFILE_V2`, `HM_HIGHLIGHT_V2`, and `HM_CLEAR_HIGHLIGHT_V2` keep verification and the one allowed page mutation on the same versioned boundary.

Captured on explicit user action from one clearly labelled task area inside the page's main content:

- sanitized page origin and path;
- document title and language;
- visible headings and bounded text blocks;
- interactive element tag, type, accessible label, selector, required/disabled state, and option labels;
- form method and sanitized action path;
- optional declaration of a website-authored `human-mode.json` manifest.

The extension keeps a count-only scope report beside the snapshot: one region checked, candidate/main-area counts, controls checked, and controls left out. The side panel uses those counts, but the report is not sent to the compile API and contains no selectors, labels, or values.

Never captured:

- field values or checked state;
- passwords, selected files, form payloads, cookies, local storage, session storage, browser history, payment data, or account credentials;
- query parameters or URL fragments.

Password controls are represented only as `sensitive-omitted`; hidden controls are counted and omitted.

Navigation, banners, footers, links, inert content, hidden content, and zero-size controls are outside the chosen task area. An input, select, or textarea needs an explicit page label. Option text, technical names and IDs, values, and checked state cannot become fallback labels. Ambiguous tied regions, unlabelled enabled controls, and regions over 40 controls stop before a snapshot is sent.

A supported-site profile cannot replace this generic safety gate. The content adapter first selects an independently safe ordinary task region. A matching profile may keep it or narrow it to a safe descendant identified by one literal element ID, then verify exact accessible-name anchors and current page-derived structure. The profile format cannot contain CSS, XPath, JavaScript, or another executable selector language, and it cannot select an ancestor, unrelated content, hidden content, or a control that the generic region excluded.

Profile schema v1 fails closed on disabled controls, grouped decisions, and link controls. It fingerprints exact ordered choice labels for supported controls, so replacing or reordering choices while keeping the same count cannot preserve a dated tested label. The ordinary live adapter's separate native-group support remains available only as an untested generic result.

The active page remains the source of every captured label, selector, required state, choice, group, and meaning. A profile never grants an origin, changes the permission request, contributes text or semantics to the snapshot, or enters the compile request. When there is no matching active profile, or when a profile is expired or drifts, Human Mode uses the safe generic capture and labels it **Untested**. If generic capture itself is unsafe or ambiguous, the read stops before anything is sent. A malformed or ambiguous registry stops even earlier, before permission.

After compilation, the panel uses `HM_VERIFY_PROFILE_V2` to repeat the current fingerprint check in the content adapter. That check follows the same no-value capture rules and returns profile status only; it does not send another page snapshot to the compiler. A changed or failed recheck can only downgrade the result to **Untested**.

The toolbar action briefly stores the active tab ID and sanitized `http(s)` origin in the extension's `chrome.storage.session`. The separately versioned local setting stores only the normalized loopback service root; the older broad address key is ignored. After a live result is visibly rendered, the panel also stores a count-only receipt containing the tab ID, selected mode, rendered step count, and a monotonic render count. None of these records stores the page path, query, fragment, labels, field content, or website session storage. They connect the user-opened panel to the active page and let the installed journey verify a visible result without retaining page content.

ClearStep's active index, the review-end state, Focus/Trust grouping, and speech lifecycle remain in the side-panel page only. Back and Next do not contact the website or compiler and do not update the count-only render receipt. When navigation would hide a card that owns a source highlight, the panel first asks the existing versioned content adapter to remove only that extension-owned highlight.

Narration uses captured page wording only through a browser speech voice whose `localService` flag is exactly true. Human Mode does not silently send captured page text to a network-backed speech voice. The spoken instruction is assembled from text already visible in the current card and split into bounded, completion-aware chunks. A local timer stops a stalled owned utterance; it does not transmit text or telemetry. If no local voice exists or speech fails, the complete wording stays visible and the panel reports that spoken instructions are unavailable.

## Authority boundary

The v0.4 live adapter has zero website action authority. Every compiled step has:

```json
{"read_only": true, "action_id": null}
```

The extension contains no command that clicks, fills, submits, purchases, deletes, navigates, or sends external communication. Source highlighting is the only page mutation. Its style and class are extension-owned, visual only, added after the user presses **Show on original page**, and removed by the same side-panel control.

The extension calls a separately exported four-route loopback service. Its strict compile envelope contains only negotiated versions and a request with the redacted snapshot, selected mode, and optional goal. Supported-site profile objects, capture evidence, fingerprints, and trust-label status are not part of that compile request. The profile can narrow an independently safe capture surface, but it cannot add fields, values, meaning, actions, risk, or authority. The compile request cannot ask for model wording, provide a supporter passport, store an answer, or name a website command. The panel renders only a matched-version result whose verifier passed, whose result is read-only, and whose steps all keep `action_id=null` and `metadata.read_only=true`. Service errors are mapped to local fixed messages; rejected content and exception text are never shown.

HM-041's installed-extension evidence uses privacy-safe crops only. The source crop contains the highlighted action element, and the second crop contains only the installed side panel below browser chrome. Raw page values are not retained in screenshot evidence.

HM-046's public-page preflight is read-only and does not perform the installed permission gesture. It reads robots.txt in memory and stops unless the policy allows the exact page. It retains the exact public page, Terms, and robots URLs; their status codes; the boolean robots allow result; the final-origin match; browser version; check time; and count-only task results. It retains no robots body, page HTML, raw labels, field values, query or fragment, or screenshots. The run uses no clicks, field changes, form submissions, or source highlight.

HM-046's separate installed public-page journey retains count-and-status evidence only. It verifies the exact granted-origin set, two forwarded compile responses, two DOM-derived visible-render receipts, one reversible **To** field highlight, 0 field values read, and 0 trusted source-page actions. It retains no public-page screenshot, page content, raw label, selector, or tab ID.

## Website relationship

Human Mode is user-owned. A website may publish a manifest, but cannot access a user's Interaction Passport. Aggregate website improvement is a future consented pathway, not active telemetry in this MVP.

A supported-site profile is Human Mode-authored test data, not website-authored authority. Even a `verified` profile and matching dated tested label mean only that Human Mode's own profile-aware read-only checks passed and the current result still matches the narrow recorded evidence. They do not mean the website reviewed, approved, endorsed, partnered with, or supplied a manifest to Human Mode, and they are not accessibility or compliance evidence.

The checked-in Bank of Canada currency-converter profile is `migration-pending`. The older HM-046 count-and-status evidence was retained, but it did not verify the richer profile-aware container, complete control semantics, source links, or current installed extension. The profile may narrow capture and detect drift, but it must remain **Untested** until one typed passing preflight record and one typed passing true unpacked-extension record bind to the exact same semantic contract digest, source revision digest, page, run window, and profile with zero field values, zero website actions, and zero browser errors. The two records also require distinct public-page and installed-extension proof fields. Expiry, drift, changed source, a failed post-compile recheck, malformed or mismatched evidence, or missing proof also keeps the result **Untested**.
