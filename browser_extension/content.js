(() => {
  const CONTENT_PROTOCOL = "human-mode-content/2";
  const ADAPTER_VERSION = "human-mode-live-adapter/0.4";
  const SNAPSHOT_VERSION = "human-mode-live-page/0.4";
  const PROFILE_SCHEMA_VERSION = "human-mode-supported-site-profile/1";
  const PROFILE_VERIFIER_VERSION = "human-mode-supported-profile-verifier/1";
  const installedAdapter = window.__HUMAN_MODE_LIVE_ADAPTER__;
  if (installedAdapter?.protocol === CONTENT_PROTOCOL
    && installedAdapter?.adapter === ADAPTER_VERSION
    && installedAdapter?.snapshot === SNAPSHOT_VERSION) return;
  window.__HUMAN_MODE_LIVE_ADAPTER__ = Object.freeze({
    protocol: CONTENT_PROTOCOL,
    adapter: ADAPTER_VERSION,
    snapshot: SNAPSHOT_VERSION,
  });

  const MAX = { headings: 40, textBlocks: 100, elements: 40 };
  const ALL_CONTROL_QUERY = "input, select, textarea, button";
  const CONTROL_QUERY = "input:not([type='hidden']), select, textarea, button";
  const DATA_CONTROL_QUERY = "input:not([type='hidden']), select, textarea";
  const MAIN_QUERY = "main, [role='main']";
  const GROUP_QUERY = "fieldset, [role='form'], [role='group'], [data-human-mode-task], .form-group, section, article";
  const PAGE_CHROME_QUERY = "header, nav, footer, [role='banner'], [role='navigation'], [role='contentinfo']";
  const PROFILE_TEXT_KINDS = new Set(["paragraph", "list-item", "notice", "legend", "label"]);
  const PROFILE_MODES = new Set(["clearstep", "focus", "trust"]);
  const PROFILE_SCOPE_KEYS = ["controls_checked", "controls_left_out", "main_areas_seen", "region_candidates_considered", "regions_checked"];
  const NON_PUBLIC_PROFILE_HOSTS = new Set([
    "localhost", "example.com", "example.net", "example.org", "example.edu",
  ]);
  const NON_PUBLIC_PROFILE_SUFFIXES = [
    ".localhost", ".local", ".test", ".example", ".invalid",
    ".example.com", ".example.net", ".example.org", ".example.edu",
  ];
  let capturedSourceNodes = new Map();

  const clean = (value, max = 1000) => String(value || "").replace(/\s+/g, " ").trim().slice(0, max);
  const hasExactKeys = (candidate, expected) => {
    if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) return false;
    const actual = Object.keys(candidate).sort();
    const wanted = [...expected].sort();
    return actual.length === wanted.length && actual.every((key, index) => key === wanted[index]);
  };
  const boundedString = (value, max, min = 1) => typeof value === "string"
    && value.length >= min && value.length <= max;
  const isNonNegativeInteger = (value) => Number.isInteger(value) && value >= 0;

  const stableHash = (value) => {
    let hash = 14695981039346656037n;
    const source = String(value || "");
    for (let index = 0; index < source.length; index += 1) {
      hash ^= BigInt(source.charCodeAt(index));
      hash = BigInt.asUintN(64, hash * 1099511628211n);
    }
    return hash.toString(16).padStart(16, "0");
  };

  const sanitizeUrl = (raw) => {
    try {
      const parsed = new URL(raw, document.baseURI);
      if (!["http:", "https:"].includes(parsed.protocol)) return null;
      parsed.username = "";
      parsed.password = "";
      parsed.search = "";
      parsed.hash = "";
      return parsed.toString();
    } catch { return null; }
  };

  const compactPlainText = (value, max) => boundedString(value, max)
    && value === value.trim().split(/\s+/).join(" ")
    && ![...value].some((character) => character.codePointAt(0) < 32);
  const validUtcTimestamp = (value) => {
    if (typeof value !== "string"
      || value.startsWith("0000-")
      || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)) return false;
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) && new Date(parsed).toISOString() === value.replace(/Z$/, ".000Z");
  };
  const validEvidenceRef = (value) => compactPlainText(value, 240)
    && value.startsWith("evidence/")
    && value.endsWith(".json")
    && !value.includes("\\")
    && !value.includes("?")
    && !value.includes("#")
    && !value.includes("%")
    && !value.includes("//")
    && !/\s/.test(value)
    && !value.split("/").some((part) => ["", ".", ".."].includes(part));
  const validProfilePage = (page) => {
    if (!hasExactKeys(page, ["origin", "path", "public_no_login"]) || page.public_no_login !== true) return false;
    try {
      if (!boundedString(page.origin, 253, 9) || !boundedString(page.path, 500)) return false;
      const origin = new URL(page.origin);
      const host = origin.hostname;
      if (origin.protocol !== "https:"
        || origin.port
        || origin.origin !== page.origin
        || origin.href !== `${page.origin}/`
        || !/^[\x21-\x7e]+$/.test(page.origin)
        || page.origin.includes("%")
        || /\s/.test(page.origin)
        || !host.includes(".")
        || host.includes(":")
        || /^\d+(?:\.\d+){3}$/.test(host)
        || host.endsWith(".")
        || host.includes("..")
        || host.split(".").some((label) => !label || label.startsWith("-") || label.endsWith("-"))
        || NON_PUBLIC_PROFILE_HOSTS.has(host)
        || NON_PUBLIC_PROFILE_SUFFIXES.some((suffix) => host.endsWith(suffix))) return false;
      if (!page.path.startsWith("/")
        || !/^[\x21-\x7e]+$/.test(page.path)
        || page.path.startsWith("//")
        || page.path.includes("//")
        || page.path.includes("\\")
        || page.path.includes("%")
        || /\s/.test(page.path)) return false;
      if (page.path.split("/").some((part) => [".", ".."].includes(part))) return false;
      const combined = new URL(page.path, `${page.origin}/`);
      return combined.origin === page.origin
        && combined.pathname === page.path
        && !combined.search
        && !combined.hash;
    } catch { return false; }
  };
  const validExpectedControl = (control) => {
    if (!hasExactKeys(control, [
      "accessible_name", "tag", "input_type", "required", "disabled", "option_count", "option_labels",
    ])) return false;
    if (!compactPlainText(control.accessible_name, 240)
      || !["input", "select", "textarea", "button"].includes(control.tag)
      || typeof control.required !== "boolean"
      || control.disabled !== false
      || !isNonNegativeInteger(control.option_count)
      || control.option_count > 80
      || !Array.isArray(control.option_labels)
      || control.option_labels.length !== control.option_count
      || !control.option_labels.every((label) => compactPlainText(label, 240))
      || new Set(control.option_labels).size !== control.option_labels.length) return false;
    const inputTypes = ["text", "button", "submit", "reset", "date", "number", "checkbox", "radio", "email", "tel", "url", "search"];
    if (!(control.input_type === null || inputTypes.includes(control.input_type))) return false;
    if (control.tag === "input" && control.input_type === null) return false;
    if (["select", "textarea"].includes(control.tag) && control.input_type !== null) return false;
    if (control.tag === "button" && !["button", "submit", "reset"].includes(control.input_type)) return false;
    return control.tag === "select"
      || ["radio", "checkbox"].includes(control.input_type)
      || control.option_count === 0;
  };
  const validGroupedDecision = (group) => hasExactKeys(group, ["accessible_name", "kind", "required", "choice_count"])
    && compactPlainText(group.accessible_name, 240)
    && ["radio", "checkbox"].includes(group.kind)
    && typeof group.required === "boolean"
    && Number.isInteger(group.choice_count)
    && group.choice_count >= 2
    && group.choice_count <= 80;
  const validStepSemantic = (step) => hasExactKeys(
    step,
    ["title", "source_accessible_name", "required", "risk", "source_kind", "choice_count"],
  )
    && compactPlainText(step.title, 240)
    && compactPlainText(step.source_accessible_name, 240)
    && typeof step.required === "boolean"
    && ["low", "medium", "high", "blocked"].includes(step.risk)
    && ["information", "decision", "document", "validation", "disclosure", "action", "support"].includes(step.source_kind)
    && isNonNegativeInteger(step.choice_count)
    && step.choice_count <= 80;
  const validSupportedProfile = (profile) => {
    if (!hasExactKeys(profile, [
      "schema_version", "profile_id", "profile_version", "verifier_version", "verification_status", "page",
      "capture_plan", "expected", "supported_modes", "checked_at", "expires_at", "fingerprint_id",
      "fallback_reason", "provenance", "claims",
    ])) return false;
    if (profile.schema_version !== PROFILE_SCHEMA_VERSION
      || !/^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$/.test(profile.profile_id)
      || !boundedString(profile.profile_version, 32, 5)
      || !/^[1-9]\d*\.\d+\.\d+$/.test(profile.profile_version)
      || profile.verifier_version !== PROFILE_VERIFIER_VERSION
      || !["verified", "migration-pending"].includes(profile.verification_status)
      || !validProfilePage(profile.page)) return false;

    const plan = profile.capture_plan;
    if (!hasExactKeys(plan, ["container", "anchors", "allowed_text_kinds", "max_controls"])
      || !hasExactKeys(plan.container, ["kind", "value", "within", "match"])
      || plan.container.kind !== "element-id"
      || !/^[A-Za-z][A-Za-z0-9_.:-]{0,119}$/.test(plan.container.value)
      || plan.container.within !== "main"
      || plan.container.match !== "exactly-one"
      || !Array.isArray(plan.anchors)
      || plan.anchors.length < 1
      || plan.anchors.length > 16
      || !plan.anchors.every((anchor) => hasExactKeys(anchor, ["kind", "value", "match"])
        && anchor.kind === "accessible-name"
        && compactPlainText(anchor.value, 240)
        && anchor.match === "exactly-one")
      || new Set(plan.anchors.map((anchor) => anchor.value)).size !== plan.anchors.length
      || !Array.isArray(plan.allowed_text_kinds)
      || plan.allowed_text_kinds.length < 1
      || plan.allowed_text_kinds.length > PROFILE_TEXT_KINDS.size
      || !plan.allowed_text_kinds.every((kind) => PROFILE_TEXT_KINDS.has(kind))
      || new Set(plan.allowed_text_kinds).size !== plan.allowed_text_kinds.length
      || !Number.isInteger(plan.max_controls)
      || plan.max_controls < 1
      || plan.max_controls > MAX.elements) return false;

    const expected = profile.expected;
    const scope = expected?.scope_counts;
    if (!hasExactKeys(expected, ["scope_counts", "controls", "grouped_decisions", "step_semantics_by_mode"])
      || !hasExactKeys(scope, PROFILE_SCOPE_KEYS)
      || !PROFILE_SCOPE_KEYS.every((key) => isNonNegativeInteger(scope[key]))
      || scope.regions_checked < 1 || scope.regions_checked > 4
      || scope.main_areas_seen < 1 || scope.main_areas_seen > 20
      || scope.region_candidates_considered < 1 || scope.region_candidates_considered > 40
      || scope.controls_checked < 1 || scope.controls_checked > MAX.elements
      || scope.controls_left_out > 160
      || !Array.isArray(expected.controls)
      || expected.controls.length < 1
      || expected.controls.length > MAX.elements
      || !expected.controls.every(validExpectedControl)
      || scope.controls_checked !== expected.controls.length
      || plan.max_controls !== scope.controls_checked) return false;
    const controlNames = expected.controls.map((control) => control.accessible_name);
    if (new Set(controlNames).size !== controlNames.length) return false;
    if (!plan.anchors.every((anchor) => controlNames.includes(anchor.value))) return false;
    if (!Array.isArray(expected.grouped_decisions) || expected.grouped_decisions.length !== 0) return false;

    if (!Array.isArray(profile.supported_modes)
      || profile.supported_modes.length < 1
      || profile.supported_modes.length > PROFILE_MODES.size
      || !profile.supported_modes.every((item) => PROFILE_MODES.has(item))
      || new Set(profile.supported_modes).size !== profile.supported_modes.length
      || !hasExactKeys(expected.step_semantics_by_mode, profile.supported_modes)) return false;
    const controlsByName = new Map(expected.controls.map((control) => [control.accessible_name, control]));
    for (const modeName of profile.supported_modes) {
      const semantics = expected.step_semantics_by_mode[modeName];
      if (!Array.isArray(semantics)
        || semantics.length !== expected.controls.length
        || !semantics.every(validStepSemantic)
        || new Set(semantics.map((step) => step.title)).size !== semantics.length
        || new Set(semantics.map((step) => step.source_accessible_name)).size !== semantics.length
        || semantics.some((step) => {
          const source = controlsByName.get(step.source_accessible_name);
          return !source || step.required !== source.required || step.choice_count !== source.option_count;
        })) return false;
    }

    if (!validUtcTimestamp(profile.checked_at) || !validUtcTimestamp(profile.expires_at)) return false;
    const checkedAt = Date.parse(profile.checked_at);
    const expiresAt = Date.parse(profile.expires_at);
    if (expiresAt <= checkedAt || expiresAt - checkedAt > 14 * 24 * 60 * 60 * 1000) return false;
    if (!/^[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?$/.test(profile.fingerprint_id)
      || profile.fallback_reason !== "This page changed or the test expired. Check the draft against the website."
      || !hasExactKeys(profile.provenance, [
        "evidence_task_id", "migration_task_id", "retained_evidence", "evidence_refs",
        "verification_evidence_refs", "migration_sources", "derivation",
      ])
      || !/^HM-\d{3}$/.test(profile.provenance.evidence_task_id)
      || !/^HM-\d{3}$/.test(profile.provenance.migration_task_id)
      || profile.provenance.retained_evidence !== "public-counts-and-status-only"
      || !Array.isArray(profile.provenance.evidence_refs)
      || profile.provenance.evidence_refs.length < 1
      || profile.provenance.evidence_refs.length > 8
      || !profile.provenance.evidence_refs.every(validEvidenceRef)
      || new Set(profile.provenance.evidence_refs).size !== profile.provenance.evidence_refs.length
      || !Array.isArray(profile.provenance.verification_evidence_refs)
      || profile.provenance.verification_evidence_refs.length > 2
      || !profile.provenance.verification_evidence_refs.every(validEvidenceRef)
      || new Set(profile.provenance.verification_evidence_refs).size !== profile.provenance.verification_evidence_refs.length
      || !Array.isArray(profile.provenance.migration_sources)
      || profile.provenance.migration_sources.length < 1
      || profile.provenance.migration_sources.length > 8
      || !profile.provenance.migration_sources.every((source) => hasExactKeys(source, ["kind", "reference"])
        && ((source.kind === "read-only-structure-inspection" && /^\d{4}-\d{2}-\d{2}$/.test(source.reference))
          || (source.kind === "repository-file"
            && compactPlainText(source.reference, 240)
            && /^(?:browser_extension|human_mode|scripts|static)\/.+\.(?:js|py|json)$/.test(source.reference)
            && !/[\\?#%]/.test(source.reference)
            && !source.reference.includes("//")
            && !/\s/.test(source.reference)
            && !source.reference.split("/").some((part) => ["", ".", ".."].includes(part)))))
      || new Set(profile.provenance.migration_sources.map((source) => `${source.kind}\n${source.reference}`)).size
        !== profile.provenance.migration_sources.length
      || profile.provenance.evidence_refs.some((reference) => profile.provenance.verification_evidence_refs.includes(reference))
      || !["historical-evidence-plus-unverified-structure-inspection", "profile-aware-preflight-and-extension"]
        .includes(profile.provenance.derivation)
      || (profile.verification_status === "verified"
        && (profile.provenance.derivation !== "profile-aware-preflight-and-extension"
          || profile.provenance.verification_evidence_refs.length !== 2))
      || (profile.verification_status === "migration-pending"
        && (profile.provenance.derivation !== "historical-evidence-plus-unverified-structure-inspection"
          || profile.provenance.verification_evidence_refs.length !== 0))
      || !hasExactKeys(profile.claims, ["website_approved", "website_endorsed", "website_manifest_backed"])
      || Object.values(profile.claims).some((claim) => claim !== false)) return false;
    return true;
  };
  const validProfileRegistry = (profiles) => {
    if (!Array.isArray(profiles) || profiles.length > 16 || !profiles.every(validSupportedProfile)) return false;
    const ids = profiles.map((profile) => profile.profile_id);
    const targets = profiles.map((profile) => `${profile.page.origin}\n${profile.page.path}`);
    const fingerprints = profiles.map((profile) => profile.fingerprint_id);
    return new Set(ids).size === ids.length
      && new Set(targets).size === targets.length
      && new Set(fingerprints).size === fingerprints.length;
  };

  const visible = (element) => {
    if (!(element instanceof Element)) return false;
    if (element.closest("[hidden], [aria-hidden='true'], [inert]")) return false;
    for (let current = element; current instanceof Element; current = current.parentElement) {
      if (Number.parseFloat(getComputedStyle(current).opacity) === 0) return false;
    }
    const style = getComputedStyle(element);
    if (["none"].includes(style.display) || ["hidden", "collapse"].includes(style.visibility)) return false;
    if (!element.getClientRects().length) return false;
    const rect = element.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };

  const inPageChrome = (element) => Boolean(element.closest(PAGE_CHROME_QUERY));
  const isDataControl = (element) => element.matches(DATA_CONTROL_QUERY);
  const isDisabled = (element) => Boolean(
    element.matches?.(":disabled") || element.disabled || element.getAttribute("aria-disabled") === "true"
  );
  const radioNameFor = (element) => element.getAttribute("name");

  const uniqueElementById = (id) => {
    if (!id) return null;
    const matches = document.querySelectorAll(`#${CSS.escape(id)}`);
    return matches.length === 1 ? matches[0] : null;
  };

  const hasAmbiguousIdReference = (ids) => ids.split(/\s+/).filter(Boolean).some((id) => (
    document.querySelectorAll(`#${CSS.escape(id)}`).length > 1
  ));

  const hasAmbiguousLabelReference = (element) => {
    const labelledBy = element.getAttribute("aria-labelledby");
    return Boolean(labelledBy && hasAmbiguousIdReference(labelledBy));
  };

  const uniqueIdSelector = (element) => {
    if (!element.id) return null;
    const selector = `#${CSS.escape(element.id)}`;
    return uniqueElementById(element.id) === element ? selector : null;
  };

  const selectorFor = (element) => {
    const ownId = uniqueIdSelector(element);
    if (ownId) return ownId;
    const parts = [];
    let current = element;
    while (current && current.nodeType === Node.ELEMENT_NODE && current !== document.body) {
      let part = current.localName;
      if (!part) break;
      const parent = current.parentElement;
      if (parent) {
        const siblings = [...parent.children].filter((child) => child.localName === current.localName);
        if (siblings.length > 1) part += `:nth-of-type(${siblings.indexOf(current) + 1})`;
      }
      parts.unshift(part);
      const parentId = parent ? uniqueIdSelector(parent) : null;
      if (parentId) {
        const selector = `${parentId} > ${parts.join(" > ")}`;
        return selector.length <= 500 ? selector : null;
      }
      current = parent;
    }
    const selector = `body > ${parts.join(" > ")}`;
    return selector.length <= 500 ? selector : null;
  };

  const regionIdentityFor = (selected) => {
    const ownId = uniqueIdSelector(selected.region);
    const rawId = clean(selected.region.id, 500);
    if (ownId && rawId && rawId.length <= 120) return `region-id:${rawId}`;
    return `region-${stableHash(`${selectorFor(selected.region)}\n${clean(selected.name.text, 400)}`)}`;
  };

  const controlTypeForIdentity = (element) => {
    if (element instanceof HTMLInputElement) return clean(element.type, 40) || "text";
    if (element instanceof HTMLButtonElement) return clean(element.getAttribute("type") || "button", 40);
    return element.localName || "control";
  };

  const stableElementId = (element, label, regionIdentity) => {
    const ownId = uniqueIdSelector(element);
    const rawId = clean(element.id, 500);
    if (ownId && rawId && rawId.length <= 120) return rawId;
    const seed = [regionIdentity, element.localName, controlTypeForIdentity(element), clean(label, 400)].join("\n");
    return `element-${stableHash(seed)}`;
  };

  const visibleText = (root, max = 400, excludeControls = false) => {
    const chunks = [];
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (!parent || !visible(parent)) continue;
      if (excludeControls && parent.closest("input, select, textarea, button, option")) continue;
      chunks.push(node.nodeValue || "");
    }
    return clean(chunks.join(" "), max);
  };

  const textFromIds = (ids) => clean(
    ids.split(/\s+/).map((id) => {
      const node = uniqueElementById(id);
      return node ? visibleText(node, 400, true) : "";
    }).join(" "),
    400,
  );

  const labelText = (label) => visibleText(label, 240, true);

  const explicitNameFor = (element) => {
    const ariaLabel = clean(element.getAttribute("aria-label"), 400);
    if (ariaLabel) return ariaLabel;
    const labelledBy = element.getAttribute("aria-labelledby");
    if (labelledBy) {
      const labelled = textFromIds(labelledBy);
      if (labelled) return labelled;
    }
    if (element.labels?.length) {
      const labels = [...element.labels].map(labelText).filter(Boolean);
      if (labels.length) return labels.join(" / ").slice(0, 400);
    }
    const wrappingLabel = element.closest("label");
    if (wrappingLabel) {
      const wrapped = labelText(wrappingLabel);
      if (wrapped) return wrapped;
    }
    const placeholder = clean(element.getAttribute("placeholder"), 400);
    if (placeholder) return placeholder;
    const title = clean(element.getAttribute("title"), 400);
    if (title) return title;
    if (element instanceof HTMLButtonElement) {
      const text = visibleText(element, 400);
      if (text) return text;
    }
    return null;
  };

  const optionsFor = (element) => {
    if (element instanceof HTMLSelectElement) {
      return [...element.options]
        .filter((option) => !option.hidden && option.getAttribute("aria-hidden") !== "true")
        .map((option) => clean(option.textContent, 240)).filter(Boolean).slice(0, 80);
    }
    if (element instanceof HTMLInputElement && ["radio", "checkbox"].includes(element.type)) {
      const label = explicitNameFor(element);
      return label ? [label] : [];
    }
    return [];
  };

  const precedingHeading = (region) => {
    let parent = region.parentElement;
    while (parent) {
      if (parent.matches(MAIN_QUERY + ", section, article")) {
        const before = [...parent.querySelectorAll("h1,h2,h3,h4,h5,h6")]
          .filter((heading) => visible(heading) && Boolean(heading.compareDocumentPosition(region) & Node.DOCUMENT_POSITION_FOLLOWING));
        if (before.length) return before.at(-1);
      }
      if (parent.matches(MAIN_QUERY)) break;
      parent = parent.parentElement;
    }
    return null;
  };

  const regionName = (region) => {
    const ariaLabel = clean(region.getAttribute("aria-label"), 400);
    if (ariaLabel) return { text: ariaLabel, node: null };
    const labelledBy = region.getAttribute("aria-labelledby");
    if (labelledBy) {
      const labelled = textFromIds(labelledBy);
      if (labelled) return { text: labelled, node: uniqueElementById(labelledBy.split(/\s+/)[0]) };
    }
    const directLegend = region.matches("fieldset") ? region.querySelector(":scope > legend") : null;
    if (directLegend && visible(directLegend)) {
      const text = visibleText(directLegend, 400, true);
      if (text) return { text, node: directLegend };
    }
    const ownHeading = region.querySelector("h1,h2,h3,h4,h5,h6");
    if (ownHeading && visible(ownHeading)) {
      const text = visibleText(ownHeading, 400, true);
      if (text) return { text, node: ownHeading };
    }
    const heading = precedingHeading(region);
    if (heading) return { text: visibleText(heading, 400, true), node: heading };
    return null;
  };

  const controlSourceFor = (region) => (
    region instanceof HTMLFormElement ? [...region.elements] : [...region.querySelectorAll(ALL_CONTROL_QUERY)]
  );

  const controlsFor = (region) => {
    const mainArea = region.closest(MAIN_QUERY);
    return controlSourceFor(region).filter((element) => (
      element.matches?.(CONTROL_QUERY)
      && visible(element)
      && !inPageChrome(element)
      && element.closest(MAIN_QUERY) === mainArea
    ));
  };

  const regionCandidate = (region) => {
    if (!visible(region) || inPageChrome(region)) return null;
    const controls = controlsFor(region);
    const name = regionName(region);
    const namedDataControls = controls.filter((control) => isDataControl(control) && explicitNameFor(control));
    if (!controls.length || !namedDataControls.length || !name?.text) return null;
    return { region, controls, name, namedDataCount: namedDataControls.length };
  };

  const unique = (nodes) => [...new Set(nodes)];
  const depth = (node) => {
    let value = 0;
    for (let current = node; current; current = current.parentElement) value += 1;
    return value;
  };

  const collapseEquivalentGroups = (candidates) => {
    const byControls = new Map();
    candidates.forEach((candidate) => {
      const key = candidate.controls.map((control) => selectorFor(control) || "unresolved-source").join("\n");
      const prior = byControls.get(key);
      if (!prior || depth(candidate.region) > depth(prior.region)) byControls.set(key, candidate);
    });
    return [...byControls.values()];
  };

  const hasOpenShadowTaskControls = (root) => {
    const pending = [root, ...root.querySelectorAll("*")];
    while (pending.length) {
      const node = pending.shift();
      const shadow = node?.shadowRoot;
      if (!shadow) continue;
      if (shadow.querySelector(ALL_CONTROL_QUERY)) return true;
      pending.push(...shadow.querySelectorAll("*"));
    }
    return false;
  };

  const isActionControl = (control) => (
    control instanceof HTMLButtonElement
    || (control instanceof HTMLInputElement && ["button", "submit", "reset", "image"].includes(control.type))
  );

  const hasDuplicateEnabledActionLabels = (controls) => {
    const labels = controls
      .filter((control) => isActionControl(control) && !isDisabled(control))
      .map((control) => clean(explicitNameFor(control), 400).toLowerCase())
      .filter(Boolean);
    return new Set(labels).size !== labels.length;
  };

  const selectedCandidateFailure = (selected, maxControls = MAX.elements) => {
    if (hasOpenShadowTaskControls(selected.region)) return "unsupported_shadow_controls";
    if (selected.controls.length > Math.min(MAX.elements, maxControls)) return "task_region_too_large";
    if (hasAmbiguousLabelReference(selected.region) || selected.controls.some(hasAmbiguousLabelReference)) {
      return "ambiguous_label_reference";
    }
    const unnamedEnabled = selected.controls.filter((control) => !isDisabled(control) && !explicitNameFor(control));
    if (unnamedEnabled.length) return "unnamed_task_controls";
    if (hasDuplicateEnabledActionLabels(selected.controls)) return "ambiguous_task_buttons";
    const missingSourceLink = selected.controls.some((control) => !selectorFor(control)) || !selectorFor(selected.region);
    return missingSourceLink ? "source_link_too_deep" : null;
  };

  const selectTaskRegion = () => {
    const mainAreas = unique([...document.querySelectorAll(MAIN_QUERY)].filter((main) => visible(main) && !inPageChrome(main)));
    if (!mainAreas.length) return { ok: false, code: "no_main_task_region" };

    const forms = unique(mainAreas.flatMap((main) => [...main.querySelectorAll("form")]))
      .map(regionCandidate).filter(Boolean);
    let candidates = forms;
    let preferLargestNamedCount = true;
    if (!candidates.length) {
      candidates = collapseEquivalentGroups(
        unique(mainAreas.flatMap((main) => [...main.querySelectorAll(GROUP_QUERY)]))
          .map(regionCandidate).filter(Boolean),
      );
      preferLargestNamedCount = false;
    }
    if (!candidates.length) return { ok: false, code: "no_clear_task_region" };

    const targetCount = preferLargestNamedCount
      ? Math.max(...candidates.map((candidate) => candidate.namedDataCount))
      : Math.min(...candidates.map((candidate) => candidate.controls.length));
    const winners = candidates.filter((candidate) => (
      preferLargestNamedCount ? candidate.namedDataCount === targetCount : candidate.controls.length === targetCount
    ));
    if (winners.length !== 1) return { ok: false, code: "ambiguous_task_regions" };

    const selected = winners[0];
    const failure = selectedCandidateFailure(selected);
    if (failure) return { ok: false, code: failure };
    return { ok: true, mainAreas, selected, candidatesConsidered: candidates.length };
  };

  const profileEvidence = (status, profile = null, fingerprint = null, reason = "no-profile") => ({
    status,
    profile_id: profile?.profile_id || null,
    profile_version: profile?.profile_version || null,
    verifier_version: profile?.verifier_version || null,
    fingerprint,
    reason,
  });

  const matchingProfileForPage = (profiles, selectedMode, nowMs = Date.now()) => {
    if (!validProfileRegistry(profiles) || !PROFILE_MODES.has(selectedMode)) {
      return { ok: false, code: "invalid_profile_registry" };
    }
    const publicUrl = sanitizeUrl(location.href);
    if (!publicUrl) return { ok: true, profile: null };
    const parsed = new URL(publicUrl);
    const targets = profiles.filter((profile) => (
      profile.page.origin === parsed.origin && profile.page.path === parsed.pathname
    ));
    if (targets.length > 1) return { ok: false, code: "ambiguous_profile_target" };
    const profile = targets[0];
    if (!profile || !profile.supported_modes.includes(selectedMode)) return { ok: true, profile: null };
    const checkedAt = Date.parse(profile.checked_at);
    const expiresAt = Date.parse(profile.expires_at);
    const now = Number(nowMs);
    if (!Number.isFinite(now) || now < checkedAt || now >= expiresAt) return { ok: true, profile: null };
    return { ok: true, profile };
  };

  const profileSelection = (genericSelection, profile) => {
    const container = uniqueElementById(profile.capture_plan.container.value);
    if (!container || !visible(container) || inPageChrome(container) || !container.closest(MAIN_QUERY)) {
      return { ok: false, code: "profile_container_changed" };
    }
    const genericRegion = genericSelection.selected.region;
    if (container !== genericRegion && !genericRegion.contains(container)) {
      return { ok: false, code: "profile_container_outside_safe_region" };
    }
    const selected = regionCandidate(container);
    if (!selected || selected.controls.some((control) => !genericSelection.selected.controls.includes(control))) {
      return { ok: false, code: "profile_container_changed" };
    }
    const failure = selectedCandidateFailure(selected, profile.capture_plan.max_controls);
    if (failure) return { ok: false, code: "profile_container_changed" };
    for (const anchor of profile.capture_plan.anchors) {
      const matches = selected.controls.filter((control) => explicitNameFor(control) === anchor.value);
      if (matches.length !== 1) return { ok: false, code: "profile_anchor_changed" };
    }
    return {
      ok: true,
      selection: {
        ...genericSelection,
        selected,
      },
    };
  };

  const buildControlGroups = (selected, capturedControls, elementIds, regionIdentity, usedIdentities) => {
    const fieldsets = unique([
      ...(selected.region.matches("fieldset") ? [selected.region] : []),
      ...selected.region.querySelectorAll("fieldset"),
    ]);
    const controlGroups = [];
    const groupSourceNodes = [];

    for (const fieldset of fieldsets) {
      if (!visible(fieldset) || fieldset.closest(PAGE_CHROME_QUERY)) continue;
      if (fieldset.parentElement?.closest("fieldset") || fieldset.querySelector(":scope fieldset")) continue;
      const legend = fieldset.querySelector(":scope > legend");
      if (!legend || !visible(legend)) continue;
      const label = visibleText(legend, 400, true);
      const selector = selectorFor(fieldset);
      if (!label || !selector) continue;

      const ownedDataControls = [...fieldset.querySelectorAll(DATA_CONTROL_QUERY)].filter((control) => (
        visible(control)
        && !isDisabled(control)
        && control.closest("fieldset") === fieldset
      ));
      const members = ownedDataControls.filter((control) => (
        control instanceof HTMLInputElement
        && ["radio", "checkbox"].includes(control.type)
      ));
      const kinds = new Set(members.map((member) => member.type));
      if (members.length < 2) continue;
      if (kinds.size !== 1 || ownedDataControls.length !== members.length) {
        return { ok: false, code: "ambiguous_control_group" };
      }
      if (members.some((member) => !capturedControls.includes(member))) {
        return { ok: false, code: "ambiguous_control_group" };
      }

      const kind = members[0].type;
      if (kind === "radio") {
        const names = members.map(radioNameFor);
        const nativeName = names[0];
        const root = members[0].getRootNode();
        const formOwner = members[0].form;
        if (
          typeof nativeName !== "string"
          || nativeName.length === 0
          || names.some((name) => name !== nativeName)
          || members.some((member) => member.form !== formOwner || member.getRootNode() !== root)
        ) {
          return { ok: false, code: "ambiguous_control_group" };
        }
        const nativeCohort = [...(root.querySelectorAll?.("input[type='radio']") || [])].filter((candidate) => (
          radioNameFor(candidate) === nativeName
          && candidate.form === formOwner
          && candidate.getRootNode() === root
          && !isDisabled(candidate)
        ));
        if (
          nativeCohort.length !== members.length
          || nativeCohort.some((candidate) => !members.includes(candidate))
        ) {
          return { ok: false, code: "ambiguous_control_group" };
        }
      }
      const rawId = clean(fieldset.id, 500);
      const groupId = uniqueIdSelector(fieldset) && rawId && rawId.length <= 110
        ? `group-${rawId}`
        : `group-${stableHash([regionIdentity, "fieldset", kind, label].join("\n"))}`;
      const memberElementIds = members.map((member) => elementIds.get(member)).filter(Boolean);
      if (memberElementIds.length !== members.length || usedIdentities.has(groupId)) {
        return { ok: false, code: "ambiguous_control_identity" };
      }
      usedIdentities.add(groupId);
      controlGroups.push({
        group_id: groupId,
        kind,
        label,
        selector,
        member_element_ids: memberElementIds,
        required: fieldset.getAttribute("aria-required") === "true"
          || (kind === "radio" && members.some((member) => (
            member.required || member.getAttribute("aria-required") === "true"
          ))),
      });
      groupSourceNodes.push([selector, fieldset]);
    }
    return { ok: true, controlGroups, groupSourceNodes };
  };

  const profileFingerprintFor = (profile, snapshot, scope) => {
    if (!PROFILE_SCOPE_KEYS.every((key) => scope[key] === profile.expected.scope_counts[key])) return null;
    if (snapshot.elements.length !== profile.expected.controls.length) return null;
    for (let index = 0; index < snapshot.elements.length; index += 1) {
      const element = snapshot.elements[index];
      const expected = profile.expected.controls[index];
      if (element.accessible_name !== expected.accessible_name
        || element.tag !== expected.tag
        || element.input_type !== expected.input_type
        || element.required !== expected.required
        || element.disabled !== expected.disabled
        || element.options.length !== expected.option_count
        || element.options.some((label, optionIndex) => label !== expected.option_labels[optionIndex])) return null;
    }
    if (snapshot.control_groups.length !== profile.expected.grouped_decisions.length) return null;
    for (let index = 0; index < snapshot.control_groups.length; index += 1) {
      const group = snapshot.control_groups[index];
      const expected = profile.expected.grouped_decisions[index];
      if (group.label !== expected.accessible_name
        || group.kind !== expected.kind
        || group.required !== expected.required
        || group.member_element_ids.length !== expected.choice_count) return null;
    }
    const structuralEvidence = {
      url: snapshot.url,
      scope,
      controls: snapshot.elements.map((element) => ({
        accessible_name: element.accessible_name,
        tag: element.tag,
        input_type: element.input_type,
        required: element.required,
        disabled: element.disabled,
        option_count: element.options.length,
        option_labels: element.options,
        selector: element.selector,
      })),
      grouped_decisions: snapshot.control_groups.map((group) => ({
        accessible_name: group.label,
        kind: group.kind,
        required: group.required,
        choice_count: group.member_element_ids.length,
        selector: group.selector,
        member_element_ids: group.member_element_ids,
      })),
    };
    return stableHash(JSON.stringify(structuralEvidence));
  };

  const buildCapture = (profiles = [], selectedMode = "clearstep") => {
    capturedSourceNodes = new Map();
    const genericSelection = selectTaskRegion();
    if (!genericSelection.ok) return genericSelection;
    const profileMatch = matchingProfileForPage(profiles, selectedMode);
    if (!profileMatch.ok) return profileMatch;
    let selection = genericSelection;
    let activeProfile = profileMatch.profile;
    let captureProfileEvidence = profileEvidence("none");
    if (activeProfile) {
      const narrowed = profileSelection(genericSelection, activeProfile);
      if (narrowed.ok) {
        selection = narrowed.selection;
      } else {
        captureProfileEvidence = profileEvidence("drifted", activeProfile, null, narrowed.code);
        activeProfile = null;
      }
    }

    const { selected } = selection;
    const allVisibleControls = [...document.querySelectorAll(CONTROL_QUERY)].filter(visible);
    const capturedControls = selected.controls.filter((control) => explicitNameFor(control));
    const regionIdentity = regionIdentityFor(selected);
    const usedIdentities = new Set();
    const elementIds = new Map();
    let passwordControls = 0;
    const elements = capturedControls.map((element) => {
      const inputType = element instanceof HTMLInputElement ? element.type : null;
      if (inputType === "password") passwordControls += 1;
      const tag = element.localName;
      const label = explicitNameFor(element);
      const elementId = stableElementId(element, label, regionIdentity);
      if (usedIdentities.has(elementId)) return null;
      usedIdentities.add(elementId);
      elementIds.set(element, elementId);
      const valueState = inputType === "password"
        ? "sensitive-omitted"
        : isDataControl(element)
          ? "not-inspected"
          : "not-applicable";
      return {
        element_id: elementId,
        tag,
        role: clean(element.getAttribute("role"), 80) || null,
        input_type: inputType || (tag === "button" ? clean(element.getAttribute("type") || "button", 40) : null),
        label,
        accessible_name: label,
        selector: selectorFor(element),
        required: Boolean(element.required || element.getAttribute("aria-required") === "true"),
        disabled: isDisabled(element),
        options: optionsFor(element),
        value_state: valueState,
        autocomplete: clean(element.getAttribute("autocomplete"), 120) || null,
      };
    });
    if (elements.some((element) => element === null)) return { ok: false, code: "ambiguous_control_identity" };
    const groupCapture = buildControlGroups(selected, capturedControls, elementIds, regionIdentity, usedIdentities);
    if (!groupCapture.ok) return groupCapture;
    const controlGroups = groupCapture.controlGroups;

    const headingNodes = [...selected.region.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(visible);
    if (selected.name.node && !headingNodes.includes(selected.name.node)) headingNodes.unshift(selected.name.node);
    const headings = unique(headingNodes).slice(0, MAX.headings).map((heading) => {
      const selector = selectorFor(heading);
      if (!selector) return null;
      return {
        level: Number(heading.localName.slice(1)) || 2,
        text: visibleText(heading, 280, true),
        selector,
      };
    }).filter((heading) => heading?.text);
    const regionNameSelector = selectorFor(selected.name.node || selected.region) || selectorFor(selected.region);
    const normalizedRegionName = clean(selected.name.text, 280);
    if (regionNameSelector && normalizedRegionName && !headings.some((heading) => heading.text === normalizedRegionName)) {
      headings.unshift({ level: 2, text: normalizedRegionName, selector: regionNameSelector });
    }
    headings.splice(MAX.headings);

    const allowedTextKinds = activeProfile ? new Set(activeProfile.capture_plan.allowed_text_kinds) : null;
    const textBlocks = [...selected.region.querySelectorAll("p, li, legend, [role='note'], [role='alert']")]
      .filter(visible).map((node) => {
        const kind = node.matches("li")
          ? "list-item"
          : node.matches("legend")
            ? "legend"
            : node.matches("[role='note'],[role='alert']")
              ? "notice"
              : "paragraph";
        return { node, kind };
      }).filter(({ kind }) => !allowedTextKinds || allowedTextKinds.has(kind))
      .slice(0, MAX.textBlocks).map(({ node, kind }) => {
        const selector = selectorFor(node);
        if (!selector) return null;
        return {
          kind,
          text: visibleText(node, 1000, true),
          selector,
        };
      }).filter((block) => block?.text);

    const forms = selected.region instanceof HTMLFormElement ? [{
      selector: selectorFor(selected.region),
      method: ["get", "post", "dialog"].includes(selected.region.method?.toLowerCase()) ? selected.region.method.toLowerCase() : "unknown",
      action_url: sanitizeUrl(selected.region.action || location.href),
      control_count: capturedControls.length,
    }] : [];

    const selectedMain = selected.region.closest(MAIN_QUERY);
    const hiddenControls = controlSourceFor(selected.region).filter((control) => (
      control.matches?.(ALL_CONTROL_QUERY)
      && control.closest(MAIN_QUERY) === selectedMain
      && !inPageChrome(control)
      && !visible(control)
    )).length;
    const manifestLink = document.querySelector("link[rel='human-mode']");
    const publicUrl = sanitizeUrl(location.href);
    const parsed = publicUrl ? new URL(publicUrl) : null;
    const snapshot = {
      schema_version: SNAPSHOT_VERSION,
      page_id: `live-${stableHash(`${publicUrl || "local-page"}\n${regionIdentity}`)}`,
      url: publicUrl,
      origin: parsed?.origin || null,
      title: clean(document.title || headings[0]?.text || "Untitled page", 500),
      language: clean(document.documentElement.lang || "und", 40),
      captured_at: new Date().toISOString(),
      headings,
      text_blocks: textBlocks,
      elements: elements.slice(0, MAX.elements),
      control_groups: controlGroups,
      forms,
      manifest_url: manifestLink?.href ? sanitizeUrl(manifestLink.href) : null,
      privacy: {
        values_transmitted: false,
        query_parameters_removed: true,
        fragment_removed: true,
        hidden_controls_omitted: hiddenControls,
        password_controls_omitted: passwordControls,
        sensitive_attributes_omitted: ["value", "checked state", "files", "form data", "cookies", "local storage"],
      },
    };
    const scope = {
      regions_checked: 1,
      region_candidates_considered: selection.candidatesConsidered,
      main_areas_seen: selection.mainAreas.length,
      controls_checked: elements.length,
      controls_left_out: Math.max(0, allVisibleControls.length - elements.length),
    };
    const sourceNodes = new Map(
      capturedControls.map((control, index) => [elements[index].selector, control]),
    );
    groupCapture.groupSourceNodes.forEach(([selector, fieldset]) => sourceNodes.set(selector, fieldset));
    capturedSourceNodes = sourceNodes;
    if (activeProfile) {
      const fingerprint = profileFingerprintFor(activeProfile, snapshot, scope);
      if (!fingerprint) {
        const genericCapture = buildCapture([], selectedMode);
        if (!genericCapture.ok) return genericCapture;
        genericCapture.profile = profileEvidence("drifted", activeProfile, null, "profile_fingerprint_changed");
        return genericCapture;
      }
      captureProfileEvidence = profileEvidence("matched", activeProfile, fingerprint, "profile-matched");
    }
    return { ok: true, snapshot, scope, profile: captureProfileEvidence };
  };

  const capturePage = () => {
    const result = buildCapture();
    if (!result.ok) {
      const error = new Error(result.code);
      error.code = result.code;
      throw error;
    }
    return result.snapshot;
  };

  const verifyProfile = (profile, selectedMode, expectedFingerprint) => {
    if (profile === null) return { ok: true, profile: profileEvidence("none") };
    if (!validSupportedProfile(profile)
      || !PROFILE_MODES.has(selectedMode)
      || typeof expectedFingerprint !== "string"
      || !/^[0-9a-f]{16}$/.test(expectedFingerprint)) {
      return { ok: false, code: "invalid_profile_plan" };
    }
    const priorSourceNodes = capturedSourceNodes;
    const result = buildCapture([profile], selectedMode);
    capturedSourceNodes = priorSourceNodes;
    if (!result.ok
      || result.profile?.status !== "matched"
      || result.profile.profile_id !== profile.profile_id
      || result.profile.profile_version !== profile.profile_version
      || result.profile.verifier_version !== profile.verifier_version
      || result.profile.fingerprint !== expectedFingerprint) {
      return {
        ok: true,
        profile: profileEvidence("drifted", profile, null, "profile_recheck_changed"),
      };
    }
    return { ok: true, profile: result.profile };
  };

  const HIGHLIGHT_CLASS = "human-mode-live-highlight";
  const HIGHLIGHT_STYLE_ID = "human-mode-live-highlight-style";
  const HIGHLIGHT_ATTRIBUTE = "data-human-mode-live-highlight-owned";
  let highlightedTarget = null;
  let highlightedAttribute = null;
  let highlightAddedClass = false;
  let highlightStyle = null;

  const highlightCss = (attribute) => `
    .${HIGHLIGHT_CLASS}[${attribute}] {
      outline: 5px solid #ffbd2e !important;
      outline-offset: 5px !important;
      box-shadow: 0 0 0 10px rgba(255, 189, 46, .23) !important;
      border-radius: 10px !important;
    }
  `;

  const clearHighlight = () => {
    if (highlightedTarget && highlightedAttribute) highlightedTarget.removeAttribute(highlightedAttribute);
    if (highlightedTarget && highlightAddedClass) highlightedTarget.classList.remove(HIGHLIGHT_CLASS);
    highlightStyle?.remove();
    highlightedTarget = null;
    highlightedAttribute = null;
    highlightAddedClass = false;
    highlightStyle = null;
    return { ok: true };
  };

  const highlight = (selector) => {
    const capturedTarget = capturedSourceNodes.get(selector);
    let currentMatches;
    try { currentMatches = [...document.querySelectorAll(selector)]; }
    catch { return { ok: false, reason: "The matching page item changed. Make the view again." }; }
    if (
      !capturedTarget
      || !capturedTarget.isConnected
      || !visible(capturedTarget)
      || currentMatches.length !== 1
      || currentMatches[0] !== capturedTarget
    ) {
      return { ok: false, reason: "The matching page item changed. Make the view again." };
    }
    clearHighlight();
    const target = capturedTarget;
    const style = document.createElement("style");
    let styleId = HIGHLIGHT_STYLE_ID;
    let styleIndex = 1;
    while (document.getElementById(styleId)) styleId = `${HIGHLIGHT_STYLE_ID}-${styleIndex++}`;
    let attribute = HIGHLIGHT_ATTRIBUTE;
    let attributeIndex = 1;
    while (document.querySelector(`[${CSS.escape(attribute)}]`)) attribute = `${HIGHLIGHT_ATTRIBUTE}-${attributeIndex++}`;
    style.id = styleId;
    style.textContent = highlightCss(attribute);
    document.documentElement.append(style);
    highlightedTarget = target;
    highlightedAttribute = attribute;
    highlightAddedClass = !target.classList.contains(HIGHLIGHT_CLASS);
    highlightStyle = style;
    target.setAttribute(attribute, "");
    if (highlightAddedClass) target.classList.add(HIGHLIGHT_CLASS);
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    return { ok: true, selector };
  };

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message?.type === "HM_STATUS_V2") {
      sendResponse({
        ok: true,
        protocol: CONTENT_PROTOCOL,
        adapter: ADAPTER_VERSION,
        snapshot: SNAPSHOT_VERSION,
      });
      return false;
    }
    if (message?.type === "HM_CAPTURE_PAGE_V2") {
      try { sendResponse(buildCapture(message.profiles, message.mode)); }
      catch { sendResponse({ ok: false, code: "page_read_failed" }); }
      return true;
    }
    if (message?.type === "HM_VERIFY_PROFILE_V2") {
      try { sendResponse(verifyProfile(message.profile, message.mode, message.fingerprint)); }
      catch { sendResponse({ ok: false, code: "profile_recheck_failed" }); }
      return true;
    }
    if (message?.type === "HM_HIGHLIGHT_V2") {
      sendResponse(highlight(message.selector));
      return false;
    }
    if (message?.type === "HM_CLEAR_HIGHLIGHT_V2") {
      sendResponse(clearHighlight());
      return false;
    }
    return false;
  });

  // Inspectable, side-effect-free functions for deterministic browser-harness validation.
  window.__HumanModeLiveTest = Object.freeze({
    capturePage,
    captureTaskRegion: buildCapture,
    verifyProfile,
    validSupportedProfile,
    sanitizeUrl,
    highlight,
    clearHighlight,
  });
})();
