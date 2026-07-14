# Human Mode Architecture v0.4

## System overview

```text
controlled synthetic sources          live page after user action
graphs + synthetic documents          bounded DOM structure and labels
                  │                                  │
                  └──────────────┬───────────────────┘
                                 ▼
                    source-specific extraction
                              │
                              ▼
                         ActionGraph
                 meaning · evidence · actions · trust
                              │
            Interaction Passport + selected mode
                              │
                              ▼
                  adaptation compiler pipeline
             deterministic canonical steps first
          optional GPT-5.6 strict wording plan second
                              │
                              ▼
                     semantic verifier
         required · optional · action · authority checks
                              │
                              ▼
                    adaptive component UI
             source evidence + mode-specific rendering
                              │
                              ▼
                 deterministic action guard
                              │
                              ▼
                  receipt + consented feedback
```

The controlled runtime can use synthetic graphs and documents. The v0.4 live adapter is DOM-only: it does not yet fuse a browser accessibility-tree snapshot, rendered screenshot, cross-origin frame, or external document. Future evidence sources must retain separate provenance rather than being blended into unexplained certainty.

## Product surfaces

- **Controlled demo:** synthetic product-vision surface with deterministic fixture guards and no real external action.
- **Browser extension:** canonical live production pilot with zero action authority.
- **Studio:** synthetic website-team concept, not a live analytics service.

The showcase FastAPI application serves the controlled demo and its synthetic routes. A separately exported loopback application serves the browser extension through four versioned read-only routes only. It has no demo, action, support, receipt, Studio, static-file, or API-documentation route. See `TARGET_ARCHITECTURE.md`.

## Authority model

The layers have deliberately unequal authority:

| Layer | May do | May not do |
|---|---|---|
| Source website / manifest | Declare transaction semantics | Read the user’s private Interaction Passport |
| ActionGraph | Represent task meaning and evidence | Execute external actions |
| GPT-5.6 adapter | Propose titles, prompts, and help text | Add fields, actions, values, authority, or consequences |
| Semantic verifier | Accept or reject a compilation | Grant action authority |
| Adaptive UI | Render and collect user decisions | Redefine the source transaction |
| Deterministic guard | Enforce declared policy | Infer intent or disability |
| Demo Director | Choreograph views and timing | Bypass any production policy or mutate canonical semantics |

## Why ActionGraph is the core artifact

Each node declares:

- semantic identity and type;
- human-readable meaning;
- required or optional state;
- source references;
- dependencies;
- risk and reversibility;
- consequence;
- data disclosed;
- available choices;
- intended UI primitive.

The browser interface is a rendering of the graph, not the source of truth.

## Compiler strategy

### Canonical deterministic compiler

`human_mode/compiler.py` contains deterministic reference compilers for two MVP scenarios and four modes. This guarantees a complete runnable product without external credentials.

### Optional GPT-5.6 wording adapter

When explicitly enabled, `human_mode/openai_adapter.py` sends the graph, selected mode, and Interaction Passport to the Responses API under a strict JSON Schema. The returned plan may change only:

- step title;
- prompt;
- help text.

It is joined back to canonical steps by exact `source_node_ids`. It cannot change:

- field requirements;
- task nodes;
- values;
- risk;
- action ID;
- authority;
- disclosures;
- consequence;
- browser execution.

### Semantic verifier

`human_mode/verifier.py` checks that:

- all required nodes remain represented;
- consequential actions remain explicit;
- no unknown graph node appears;
- optional-only steps do not become required;
- child purchase stays blocked;
- all executable actions are declared by the graph.

Compilation is rejected when verification fails.

## Evidence synchronization

The controlled UI maintains a source-evidence contract for every adapted step:

```text
compiled step
  ├── source_node_ids
  ├── evidence label
  ├── evidence state: mapped | guarded
  └── source selector / document reference
```

When the active step changes, the original source page receives a scoped highlight for the corresponding field, instruction, product, or authority boundary. The highlight is explanatory only; it does not alter the source transaction.

## Mode transitions and state preservation

Changing modes initiates a visible recompile of the same ActionGraph. Compatible values and task position are preserved by semantic node identity rather than DOM position. Scenario changes intentionally reset incompatible selection and Action Map state.

## Deterministic action policy

`human_mode/guard.py`:

- rejects undeclared actions;
- rejects purchase in the child flow regardless of approvals;
- requires transaction review;
- requires consequence acknowledgment;
- disallows public-service submission in PicturePath.

The model never decides whether a consequential action is allowed.

## Supported decision-making

A support request includes:

- one approved contact;
- one share type;
- exactly one ActionGraph node;
- one note;
- explicit consent;
- a 30-minute expiry.

The server rejects multi-node scopes at schema validation time.

## Receipts

The receipt canonicalizes:

- timestamp;
- scenario and mode;
- action and outcome;
- values;
- disclosures;
- supporter shares;
- source-node IDs.

It computes SHA-256 over that canonical payload. This is an integrity indicator for the prototype, not a legal signature.

## Website manifest

The planned live protocol discovers a manifest only through an explicit page declaration such as `<link rel="human-mode" href="...">`. The current `.well-known/human-mode.json` route is a controlled fixture surface; it is not generic discovery logic.

A validated website-authored manifest may declare task semantics such as:

- task goal;
- required and optional fields;
- consequential and blocked actions;
- field explanations;
- help contact;
- privacy contract;
- authority contract when relevant.

Page evidence and manifest evidence remain separate. Conflicts must be shown for review, and a manifest can never grant website-action authority to the live adapter. See `SUPPORTED_SITE_PROFILE.md` for the separate Human Mode-authored tested-page profile contract.

## Cinematic presentation layer

The compiler theatre, progressive evidence ribbon, source highlighting, mode crossfades, spotlights, and Demo Director are presentation surfaces over real product state.

Demo Director declares 12 scenes with a nominal total of 90 seconds. Scene actions use the same public UI controls and backend routes as a user. Accelerated mode scales wait time only. It does not alter graph semantics, approvals, or policy.

The automated showcase recorder uses deterministic browser-frame capture and FFmpeg encoding. This avoids a dependency on Playwright’s optional bundled video encoder and makes the capture path reproducible with a system Chromium and FFmpeg.

## Technology choices

- FastAPI and Pydantic for a strict typed backend.
- Plain HTML, CSS, and JavaScript for minimal dependency and direct inspection.
- JSON Schema for handoff and validation.
- Playwright for browser-level proof.
- Pillow and FFmpeg for release previews and showcase capture.
- ReportLab for the synthetic source document.
- No database for the MVP; persistent identity and memory remain intentionally out of scope.

---

## v0.4 live-page adapter

The live adapter is a separate, lower-authority route from the controlled fixture runtime.

```text
user presses Make my view
              │
              ▼
optional permission for active origin only
              │
              ▼
content.js selects one labelled main task area
(navigation, links, hidden/inert content left out)
              │
              ▼
content.js captures bounded structure
(no values, files, cookies, storage, query, fragment)
              │
              ▼
LivePageSnapshot ── strict Pydantic contract
              │
              ▼
live_adapter.py ── deterministic candidate graph
              │
              ├── source selectors
              ├── required / optional state
              ├── disclosure classification
              ├── consequence classification
              └── zero action authority
              │
              ▼
optional GPT-5.6 wording-only plan
              │
              ▼
seven semantic verification checks
              │
              ▼
side panel + user-requested source highlight
```

### Live capture contract

`human_mode/live_models.py` forbids undeclared fields. A raw `value` property therefore fails validation rather than being ignored. URL validation strips query strings and fragments and rejects embedded credentials.

The content adapter uses `not-inspected` for ordinary data-entry values and `sensitive-omitted` for password controls. It does not read the live value to determine whether a user has typed anything.

Before building that existing snapshot, the extension deterministically selects one clearly labelled region inside visible main content. A real form with named data controls is preferred; otherwise the smallest supported labelled fieldset, form/group role, task marker, form group, section, or article is used. Equivalent nested wrappers collapse to their smallest representation. Equal candidates fail closed. Page chrome, links, inert or `aria-hidden` content, and zero-size controls are excluded.

Input, select, and textarea names may come from explicit ARIA, associated or wrapping labels, placeholder, or title. They never fall back to option text, technical `name`/`id`, values, or checked state. An enabled unnamed control or a selected region over 40 controls stops before compilation.

Radio or checkbox controls with one explicit visible fieldset legend may be declared in `LivePageSnapshot.control_groups`. Every enabled data control owned by that fieldset must belong to the same supported kind. Native radio members must also share one exact nonempty name, form owner, and DOM root, and the fieldset must contain the complete enabled native cohort; otherwise capture stops before a snapshot is sent. Names are compared transiently and never enter the snapshot. The normalized group names its exact fieldset selector and the stable IDs of its enabled members. The compiler produces one semantic choice at the first member's presentation position while retaining the exact selector, source reference, and raw required state for every choice. Disclosure language in either the legend or a member label preserves medium risk and a plain consequence instead of being downgraded to a low-risk decision. A required radio group never marks each radio choice as individually required. Grouped choice IDs use a readable source slug plus a 128-bit source-identity digest and fail closed if uniqueness cannot be proven. Older snapshots without `control_groups` retain element-level behavior.

Live node IDs combine a readable source identity with a deterministic source hash, so labels that collapse to the same slug cannot make node identity depend on encounter order. Source-reference IDs independently namespace goal, group, and element evidence, then combine a readable slug with a digest of the source type, raw identity, and exact selector. A hostile element ID therefore cannot impersonate a group or goal source reference. The graph ID fingerprints the emitted semantic graph in source order, including node tags, exact source and choice order, required state, group membership, and structural value-state markers. Capture timestamps, capture IDs, presentation mode, and deterministic versus wording-only model provenance are excluded. Compiler provenance remains visible reporting metadata, but wording cannot create a new semantic graph identity. Presentation steps use their semantic node ID rather than their displayed step number.

Source order and mode-specific presentation order remain explicit, neutral step metadata. Candidate live graphs keep `edges=[]` and node `dependencies=[]`; adjacency never creates an inferred `requires` relation or prerequisite.

Selection evidence remains in the extension as integer counts only: regions checked, candidates and main areas considered, controls checked, and controls left out. The API receives the strict `LivePageSnapshot`; no field values or checked state enter the group contract.

### Extension runtime contract

`human_mode/live_service.py` exports the extension runtime separately from `human_mode/api.py`. The side panel accepts only an exact HTTP `127.0.0.1` or `localhost` service root and uses the isolated runtime on port 8001 by default. It checks health, then negotiates exact API, adapter, snapshot, and result versions plus the zero-action authority contract before any Chrome origin permission request, content-script injection, page capture, or compilation.

The compile request repeats those versions and carries only the strict page snapshot, selected mode, and optional goal. It cannot request model wording, pass a supporter passport, store answers, or name an action. The runtime constructs deterministic compilation with model use disabled. Validation, version, compile, route, and unexpected failures use allowlisted codes and fixed messages without echoing rejected input or captured page content.

The panel renders only an exact-version response whose verification passed, whose result remains read-only, and whose steps all have `action_id=null` and `metadata.read_only=true`. A fresh negotiation runs for every **Make my view** action so a changed or stale service cannot reuse an earlier handshake.

The injected adapter also has a versioned content protocol. After current `content.js` is injected, the panel sends a side-effect-free status message and checks the content protocol, adapter version, and snapshot version before sending the versioned capture message. Versioned capture and highlight message names prevent an older retained listener from winning after an extension reload. A future content-adapter contract change must bump this protocol.

### Live authority contract

`human_mode/live_adapter.py` generates only `CompiledStep` objects with `action_id=None` and `metadata.read_only=true`. A source button may highlight its linked selector; no command exists for click, fill, submit, navigation, purchase, deletion, or communication.

### Live semantic checks

1. Required controls and groups remain required without making radio choices individually required.
2. Optional controls and groups remain optional.
3. Every step and grouped choice retains an exact source selector.
4. No action authority is introduced.
5. Consequence-bearing controls expose their consequence.
6. No form values enter the snapshot.
7. Query parameters and fragments are absent.

### Extension permission posture

- Fixed hosts: local compiler only.
- Arbitrary web origins: optional and requested after the user presses compile.
- No global `content_scripts` declaration.
- No history, cookies, tabs, webRequest, downloads, clipboard, or native-messaging permission.

### Candidate status

Without a website-authored manifest, the live graph is explicitly a **candidate ActionGraph** inferred from visible structure. It must not be represented as authoritative transaction semantics. Partner manifests and adversarial page validation remain future work.
