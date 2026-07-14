(() => {
  class UserMessage extends Error {
    constructor(message, code) {
      super(message);
      this.name = "UserMessage";
      this.code = code;
    }
  }
  const SERVICE_ADDRESS_KEY = "humanModeServiceAddressV1";
  const DEFAULT_SERVICE_ADDRESS = "http://127.0.0.1:8001";
  const VERSION_MISMATCH_MESSAGE = "This Human Mode extension and local app need the same version. Update or restart both, then try again.";
  const LOCAL_ADDRESS_MESSAGE = "Use the Human Mode app running on this computer.";
  const COMPILE_FAILURE_MESSAGE = "Human Mode could not make this view. Try again.";
  const UNSAFE_RESULT_MESSAGE = "Human Mode stopped because the local app returned an unsafe view.";
  const CONTENT_PROTOCOL = "human-mode-content/2";
  const PROFILE_LIST_VERSION = "human-mode-supported-profiles/1";
  const PROFILE_SCHEMA_VERSION = "human-mode-supported-site-profile/1";
  const PROFILE_VERIFIER_VERSION = "human-mode-supported-profile-verifier/1";
  const MAX_PROFILE_RESPONSE_BYTES = 320 * 1024;
  const CONTRACT_VERSIONS = Object.freeze({
    api: "human-mode-extension-api/1",
    adapter: "human-mode-live-adapter/0.4",
    snapshot: "human-mode-live-page/0.4",
    result: "human-mode-live-result/0.4",
    profiles: PROFILE_LIST_VERSION,
  });
  const PROFILE_TEXT_KINDS = new Set(["paragraph", "list-item", "notice", "legend", "label"]);
  const PROFILE_MODES = new Set(["clearstep", "focus", "trust"]);
  const PROFILE_SCOPE_KEYS = ["controls_checked", "controls_left_out", "main_areas_seen", "region_candidates_considered", "regions_checked"];
  const PROFILE_HISTORY_FIELD = "provenance";
  const NON_PUBLIC_PROFILE_HOSTS = new Set([
    "localhost", "example.com", "example.net", "example.org", "example.edu",
  ]);
  const NON_PUBLIC_PROFILE_SUFFIXES = [
    ".localhost", ".local", ".test", ".example", ".invalid",
    ".example.com", ".example.net", ".example.org", ".example.edu",
  ];
  const $ = (selector) => document.querySelector(selector);
  const state = {
    result: null,
    scope: null,
    tabId: null,
    serviceAddress: DEFAULT_SERVICE_ADDRESS,
    serviceConnected: null,
    capabilities: null,
    profiles: null,
    profileEvidence: null,
    highlightedSourceButton: null,
    activeStepIndex: 0,
    clearStepComplete: false,
    stepTransitioning: false,
    speechUtterance: null,
    speechQueue: [],
    speechWatchdog: null,
    speechToken: 0,
  };
  const elements = {
    compile: $("#compileButton"), status: $("#statusText"), empty: $("#emptyStage"), result: $("#resultPanel"),
    goal: $("#goalInput"), backend: $("#backendInput"), saveBackend: $("#saveBackendButton"),
    sourceHost: $("#sourceHost"), resultGoal: $("#resultGoal"), resultSummary: $("#resultSummary"), scopeSummary: $("#scopeSummary"),
    trustNote: $("#trustNote"),
    verified: $("#verifiedPill"), proof: $("#proofStrip"), steps: $("#stepList"),
    modeDescription: $("#modeDescription"), stepProgress: $("#stepProgress"),
    stepAnnouncement: $("#stepAnnouncement"), stepBack: $("#stepBackButton"),
    stepNext: $("#stepNextButton"), readStep: $("#readStepButton"),
    stopReading: $("#stopReadingButton"), speechStatus: $("#speechStatus"),
    reviewComplete: $("#reviewCompletePanel"),
    warningBox: $("#warningBox"), warnings: $("#warningList"),
    runtime: $("#runtimeState"), runtimeText: $("#runtimeStateText"),
  };

  const text = (node, value) => { if (node) node.textContent = value; };
  const mode = () => document.querySelector("input[name='mode']:checked")?.value || "clearstep";
  const setStatus = (message, tone = "neutral") => {
    text(elements.status, message);
    if (elements.status) elements.status.dataset.tone = tone;
  };
  const setRuntimeState = (connection) => {
    const messages = {
      checking: "View only · Checking local app",
      connected: "View only · Local app connected",
      offline: "View only · Start local app",
      incompatible: "View only · Update local app",
    };
    state.serviceConnected = connection === "connected" ? true : connection === "offline" ? false : null;
    if (elements.runtime) elements.runtime.dataset.connection = connection;
    text(elements.runtimeText, messages[connection] || messages.checking);
  };

  const hasExactKeys = (candidate, expected) => {
    if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) return false;
    const actual = Object.keys(candidate).sort();
    const wanted = [...expected].sort();
    return actual.length === wanted.length && actual.every((key, index) => key === wanted[index]);
  };

  const compactProfileText = (value, max) => typeof value === "string"
    && value.length > 0
    && value.length <= max
    && value === value.trim().split(/\s+/).join(" ")
    && ![...value].some((character) => character.codePointAt(0) < 32);
  const profileInteger = (value, max = Number.MAX_SAFE_INTEGER, min = 0) => Number.isInteger(value)
    && value >= min && value <= max;
  const profileEvidenceRef = (value) => compactProfileText(value, 240)
    && value.startsWith("evidence/")
    && value.endsWith(".json")
    && !/[\\?#%]/.test(value)
    && !value.includes("//")
    && !/\s/.test(value)
    && !value.split("/").some((part) => ["", ".", ".."].includes(part));
  const validProfileTimestamp = (value) => {
    if (typeof value !== "string"
      || value.startsWith("0000-")
      || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)) return false;
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) && new Date(parsed).toISOString() === value.replace(/Z$/, ".000Z");
  };
  const validProfilePage = (page) => {
    if (!hasExactKeys(page, ["origin", "path", "public_no_login"]) || page.public_no_login !== true) return false;
    try {
      if (!compactProfileText(page.origin, 253) || !compactProfileText(page.path, 500)) return false;
      const origin = new URL(page.origin);
      const combined = new URL(page.path, `${page.origin}/`);
      const host = origin.hostname;
      return origin.protocol === "https:"
        && !origin.port
        && origin.origin === page.origin
        && origin.href === `${page.origin}/`
        && /^[\x21-\x7e]+$/.test(page.origin)
        && !page.origin.includes("%")
        && !/\s/.test(page.origin)
        && host.includes(".")
        && !host.includes(":")
        && !/^\d+(?:\.\d+){3}$/.test(host)
        && !host.endsWith(".")
        && !host.includes("..")
        && !host.split(".").some((label) => !label || label.startsWith("-") || label.endsWith("-"))
        && !NON_PUBLIC_PROFILE_HOSTS.has(host)
        && !NON_PUBLIC_PROFILE_SUFFIXES.some((suffix) => host.endsWith(suffix))
        && page.path.startsWith("/")
        && /^[\x21-\x7e]+$/.test(page.path)
        && !page.path.startsWith("//")
        && !page.path.includes("//")
        && !page.path.includes("\\")
        && !page.path.includes("%")
        && !/\s/.test(page.path)
        && !page.path.split("/").some((part) => [".", ".."].includes(part))
        && combined.origin === page.origin
        && combined.pathname === page.path
        && !combined.search
        && !combined.hash;
    } catch { return false; }
  };
  const validProfileControl = (control) => {
    if (!hasExactKeys(control, [
      "accessible_name", "tag", "input_type", "required", "disabled", "option_count", "option_labels",
    ])
      || !compactProfileText(control.accessible_name, 240)
      || !["input", "select", "textarea", "button"].includes(control.tag)
      || typeof control.required !== "boolean"
      || control.disabled !== false
      || !profileInteger(control.option_count, 80)
      || !Array.isArray(control.option_labels)
      || control.option_labels.length !== control.option_count
      || !control.option_labels.every((label) => compactProfileText(label, 240))
      || new Set(control.option_labels).size !== control.option_labels.length) return false;
    const inputTypes = ["text", "button", "submit", "reset", "date", "number", "checkbox", "radio", "email", "tel", "url", "search"];
    if (!(control.input_type === null || inputTypes.includes(control.input_type))) return false;
    if (control.tag === "input" && control.input_type === null) return false;
    if (["select", "textarea"].includes(control.tag) && control.input_type !== null) return false;
    if (control.tag === "button" && !["button", "submit", "reset"].includes(control.input_type)) return false;
    return control.tag === "select" || ["radio", "checkbox"].includes(control.input_type) || control.option_count === 0;
  };
  const validProfileStep = (step) => hasExactKeys(
    step,
    ["title", "source_accessible_name", "required", "risk", "source_kind", "choice_count"],
  )
    && compactProfileText(step.title, 240)
    && compactProfileText(step.source_accessible_name, 240)
    && typeof step.required === "boolean"
    && ["low", "medium", "high", "blocked"].includes(step.risk)
    && ["information", "decision", "document", "validation", "disclosure", "action", "support"].includes(step.source_kind)
    && profileInteger(step.choice_count, 80);
  const validSupportedProfile = (profile) => {
    if (!hasExactKeys(profile, [
      "schema_version", "profile_id", "profile_version", "verifier_version", "verification_status", "page",
      "capture_plan", "expected", "supported_modes", "checked_at", "expires_at", "fingerprint_id",
      "fallback_reason", PROFILE_HISTORY_FIELD, "claims",
    ])
      || profile.schema_version !== PROFILE_SCHEMA_VERSION
      || !/^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$/.test(profile.profile_id)
      || !compactProfileText(profile.profile_version, 32)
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
      || !profileInteger(plan.anchors.length, 16, 1)
      || !plan.anchors.every((anchor) => hasExactKeys(anchor, ["kind", "value", "match"])
        && anchor.kind === "accessible-name"
        && compactProfileText(anchor.value, 240)
        && anchor.match === "exactly-one")
      || new Set(plan.anchors.map((anchor) => anchor.value)).size !== plan.anchors.length
      || !Array.isArray(plan.allowed_text_kinds)
      || !profileInteger(plan.allowed_text_kinds.length, PROFILE_TEXT_KINDS.size, 1)
      || !plan.allowed_text_kinds.every((kind) => PROFILE_TEXT_KINDS.has(kind))
      || new Set(plan.allowed_text_kinds).size !== plan.allowed_text_kinds.length
      || !profileInteger(plan.max_controls, 40, 1)) return false;

    const expected = profile.expected;
    const scope = expected?.scope_counts;
    if (!hasExactKeys(expected, ["scope_counts", "controls", "grouped_decisions", "step_semantics_by_mode"])
      || !hasExactKeys(scope, PROFILE_SCOPE_KEYS)
      || !PROFILE_SCOPE_KEYS.every((key) => profileInteger(scope[key], key === "controls_left_out" ? 160 : 40, key === "controls_left_out" ? 0 : 1))
      || scope.regions_checked > 4
      || scope.main_areas_seen > 20
      || !Array.isArray(expected.controls)
      || !profileInteger(expected.controls.length, 40, 1)
      || !expected.controls.every(validProfileControl)
      || scope.controls_checked !== expected.controls.length
      || plan.max_controls !== scope.controls_checked) return false;
    const controlNames = expected.controls.map((control) => control.accessible_name);
    if (new Set(controlNames).size !== controlNames.length
      || !plan.anchors.every((anchor) => controlNames.includes(anchor.value))) return false;
    if (!Array.isArray(expected.grouped_decisions) || expected.grouped_decisions.length !== 0) return false;
    if (!Array.isArray(profile.supported_modes)
      || !profileInteger(profile.supported_modes.length, PROFILE_MODES.size, 1)
      || !profile.supported_modes.every((item) => PROFILE_MODES.has(item))
      || new Set(profile.supported_modes).size !== profile.supported_modes.length
      || !hasExactKeys(expected.step_semantics_by_mode, profile.supported_modes)) return false;
    const controlsByName = new Map(expected.controls.map((control) => [control.accessible_name, control]));
    for (const modeName of profile.supported_modes) {
      const steps = expected.step_semantics_by_mode[modeName];
      if (!Array.isArray(steps)
        || steps.length !== expected.controls.length
        || !steps.every(validProfileStep)
        || new Set(steps.map((step) => step.title)).size !== steps.length
        || new Set(steps.map((step) => step.source_accessible_name)).size !== steps.length
        || steps.some((step) => {
          const source = controlsByName.get(step.source_accessible_name);
          return !source || source.required !== step.required || source.option_count !== step.choice_count;
        })) return false;
    }

    if (!validProfileTimestamp(profile.checked_at)
      || !validProfileTimestamp(profile.expires_at)
      || Date.parse(profile.expires_at) <= Date.parse(profile.checked_at)
      || Date.parse(profile.expires_at) - Date.parse(profile.checked_at) > 14 * 24 * 60 * 60 * 1000
      || !/^[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?$/.test(profile.fingerprint_id)
      || profile.fallback_reason !== "This page changed or the test expired. Check the draft against the website.") return false;
    const historyRecord = profile[PROFILE_HISTORY_FIELD];
    if (!hasExactKeys(historyRecord, [
      "evidence_task_id", "migration_task_id", "retained_evidence", "evidence_refs",
      "verification_evidence_refs", "migration_sources", "derivation",
    ])
      || !/^HM-\d{3}$/.test(historyRecord.evidence_task_id)
      || !/^HM-\d{3}$/.test(historyRecord.migration_task_id)
      || historyRecord.retained_evidence !== "public-counts-and-status-only"
      || !Array.isArray(historyRecord.evidence_refs)
      || !profileInteger(historyRecord.evidence_refs.length, 8, 1)
      || !historyRecord.evidence_refs.every(profileEvidenceRef)
      || new Set(historyRecord.evidence_refs).size !== historyRecord.evidence_refs.length
      || !Array.isArray(historyRecord.verification_evidence_refs)
      || historyRecord.verification_evidence_refs.length > 2
      || !historyRecord.verification_evidence_refs.every(profileEvidenceRef)
      || new Set(historyRecord.verification_evidence_refs).size !== historyRecord.verification_evidence_refs.length
      || !Array.isArray(historyRecord.migration_sources)
      || !profileInteger(historyRecord.migration_sources.length, 8, 1)
      || !historyRecord.migration_sources.every((source) => hasExactKeys(source, ["kind", "reference"])
        && ((source.kind === "read-only-structure-inspection" && /^\d{4}-\d{2}-\d{2}$/.test(source.reference))
          || (source.kind === "repository-file"
            && compactProfileText(source.reference, 240)
            && /^(?:browser_extension|human_mode|scripts|static)\/.+\.(?:js|py|json)$/.test(source.reference)
            && !/[\\?#%]/.test(source.reference)
            && !source.reference.includes("//")
            && !/\s/.test(source.reference)
            && !source.reference.split("/").some((part) => ["", ".", ".."].includes(part)))))
      || new Set(historyRecord.migration_sources.map((source) => `${source.kind}\n${source.reference}`)).size
        !== historyRecord.migration_sources.length
      || historyRecord.evidence_refs.some((reference) => historyRecord.verification_evidence_refs.includes(reference))
      || !["historical-evidence-plus-unverified-structure-inspection", "profile-aware-preflight-and-extension"].includes(historyRecord.derivation)
      || (profile.verification_status === "verified"
        && (historyRecord.derivation !== "profile-aware-preflight-and-extension" || historyRecord.verification_evidence_refs.length !== 2))
      || (profile.verification_status === "migration-pending"
        && (historyRecord.derivation !== "historical-evidence-plus-unverified-structure-inspection" || historyRecord.verification_evidence_refs.length !== 0))
      || !hasExactKeys(profile.claims, ["website_approved", "website_endorsed", "website_manifest_backed"])
      || Object.values(profile.claims).some((claim) => claim !== false)) return false;
    return true;
  };
  const validProfileEnvelope = (envelope) => {
    if (!hasExactKeys(envelope, ["schema_version", "profiles"])
      || envelope.schema_version !== PROFILE_LIST_VERSION
      || !Array.isArray(envelope.profiles)
      || envelope.profiles.length > 16
      || !envelope.profiles.every(validSupportedProfile)
      || new TextEncoder().encode(JSON.stringify(envelope)).length > 256 * 1024) return false;
    const ids = envelope.profiles.map((profile) => profile.profile_id);
    const targets = envelope.profiles.map((profile) => `${profile.page.origin}\n${profile.page.path}`);
    const fingerprints = envelope.profiles.map((profile) => profile.fingerprint_id);
    return new Set(ids).size === ids.length
      && new Set(targets).size === targets.length
      && new Set(fingerprints).size === fingerprints.length;
  };

  const normalizeLoopbackServiceAddress = (value) => {
    try {
      const raw = String(value || "").trim();
      if (!/^http:\/\/(?:localhost|127\.0\.0\.1)(?::[1-9]\d{0,4})?\/?$/i.test(raw)) {
        throw new Error("not-local");
      }
      const parsed = new URL(raw);
      if (parsed.protocol !== "http:"
        || !["localhost", "127.0.0.1"].includes(parsed.hostname)
        || parsed.username
        || parsed.password
        || parsed.pathname !== "/"
        || parsed.search
        || parsed.hash) {
        throw new Error("not-local");
      }
      return parsed.origin;
    } catch {
      throw new UserMessage(LOCAL_ADDRESS_MESSAGE, "service_address_not_local");
    }
  };

  const versionsMatch = (candidate) => hasExactKeys(candidate, Object.keys(CONTRACT_VERSIONS))
    && Object.entries(CONTRACT_VERSIONS).every(([key, value]) => candidate[key] === value);

  const compatibleCapabilities = (candidate) => {
    if (!hasExactKeys(candidate, ["compatible", "versions", "supported_modes", "capture", "authority"])) return false;
    if (candidate.compatible !== true || !versionsMatch(candidate.versions)) return false;
    if (!Array.isArray(candidate.supported_modes)
      || !["clearstep", "focus", "trust"].every((item) => candidate.supported_modes.includes(item))) return false;
    if (!hasExactKeys(candidate.capture, [
      "page_structure", "accessible_labels", "required_state", "choice_labels", "field_values",
      "cookies", "local_storage", "password_values", "query_parameters",
    ])) return false;
    if (!["page_structure", "accessible_labels", "required_state", "choice_labels"]
      .every((key) => candidate.capture[key] === true)) return false;
    if (!["field_values", "cookies", "local_storage", "password_values", "query_parameters"]
      .every((key) => candidate.capture[key] === false)) return false;
    if (!hasExactKeys(candidate.authority, [
      "read_only", "click", "fill", "submit", "purchase", "delete", "sign", "navigate", "external_communication",
    ])) return false;
    return candidate.authority.read_only === true
      && ["click", "fill", "submit", "purchase", "delete", "sign", "navigate", "external_communication"]
        .every((key) => candidate.authority[key] === false);
  };

  const readContractJson = async (response) => {
    try {
      return await response.json();
    } catch {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_contract_malformed");
    }
  };

  const readBoundedProfileJson = async (response) => {
    const fail = () => { throw new UserMessage(VERSION_MISMATCH_MESSAGE, "profile_registry_mismatch"); };
    const lengthHeader = response.headers?.get?.("content-length");
    if (lengthHeader !== null && lengthHeader !== undefined) {
      const declared = Number(lengthHeader);
      if (!Number.isInteger(declared) || declared < 0 || declared > MAX_PROFILE_RESPONSE_BYTES) fail();
    }
    if (response.body?.getReader) {
      const reader = response.body.getReader();
      const chunks = [];
      let total = 0;
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (!(value instanceof Uint8Array)) fail();
          total += value.byteLength;
          if (total > MAX_PROFILE_RESPONSE_BYTES) {
            await reader.cancel();
            fail();
          }
          chunks.push(value);
        }
        const bytes = new Uint8Array(total);
        let offset = 0;
        chunks.forEach((chunk) => { bytes.set(chunk, offset); offset += chunk.byteLength; });
        return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
      } catch (error) {
        if (error instanceof UserMessage) throw error;
        fail();
      }
    }
    try {
      const payload = await response.json();
      if (new TextEncoder().encode(JSON.stringify(payload)).length > MAX_PROFILE_RESPONSE_BYTES) fail();
      return payload;
    } catch (error) {
      if (error instanceof UserMessage) throw error;
      fail();
    }
    return null;
  };

  const checkBackend = async () => {
    setRuntimeState("checking");
    state.capabilities = null;
    state.profiles = null;
    try {
      state.serviceAddress = normalizeLoopbackServiceAddress(state.serviceAddress);
      const healthResponse = await fetch(`${state.serviceAddress}/api/extension/v1/health`, {
        method: "GET",
        headers: { accept: "application/json" },
        cache: "no-store",
        redirect: "error",
      });
      if (!healthResponse.ok) throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_health_mismatch");
      const health = await readContractJson(healthResponse);
      if (!hasExactKeys(health, ["status", "service", "api_version", "transport", "read_only"])
        || health.status !== "ok"
        || health.service !== "human-mode-extension"
        || health.api_version !== CONTRACT_VERSIONS.api
        || health.transport !== "loopback"
        || health.read_only !== true) {
        throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_health_mismatch");
      }
      const capabilityResponse = await fetch(`${state.serviceAddress}/api/extension/v1/capabilities`, {
        method: "POST",
        headers: { accept: "application/json", "content-type": "application/json" },
        cache: "no-store",
        redirect: "error",
        body: JSON.stringify({ versions: CONTRACT_VERSIONS }),
      });
      if (!capabilityResponse.ok) throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_version_mismatch");
      const capabilities = await readContractJson(capabilityResponse);
      if (!compatibleCapabilities(capabilities)) {
        throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_version_mismatch");
      }
      const profileResponse = await fetch(`${state.serviceAddress}/api/extension/v1/profiles`, {
        method: "GET",
        headers: { accept: "application/json" },
        cache: "no-store",
        redirect: "error",
      });
      if (!profileResponse.ok) throw new UserMessage(VERSION_MISMATCH_MESSAGE, "profile_registry_mismatch");
      const profileEnvelope = await readBoundedProfileJson(profileResponse);
      if (!validProfileEnvelope(profileEnvelope)) {
        throw new UserMessage(VERSION_MISMATCH_MESSAGE, "profile_registry_mismatch");
      }
      state.capabilities = capabilities;
      state.profiles = profileEnvelope.profiles;
      setRuntimeState("connected");
      return true;
    } catch (error) {
      if (error instanceof UserMessage) {
        setRuntimeState(error.code === "service_address_not_local" ? "offline" : "incompatible");
        throw error;
      }
      setRuntimeState("offline");
      return false;
    }
  };
  const hostFrom = (url) => { try { return new URL(url).host; } catch { return "Original website"; } };
  const itemCount = (count, other = false) => `${count} ${other ? "other " : ""}page ${count === 1 ? "item" : "items"}`;
  const SYNTHETIC_DEMO_HOSTS = new Set(["localhost", "127.0.0.1", "northstar.test", "services.example.test", "demo.local"]);
  const pageIdentity = (url) => {
    try {
      const parsed = new URL(url);
      if (!["http:", "https:"].includes(parsed.protocol)) return null;
      return { origin: parsed.origin, path: parsed.pathname };
    } catch { return null; }
  };

  const make = (tag, className, content) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  };

  const kindLabel = (kind) => ({
    information: "Information",
    decision: "Choice",
    document: "File",
    disclosure: "Information sharing",
    action: "Website button",
    source: "Page item",
  }[String(kind || "source").replace("_", " ")] || "Page item");

  const importanceLabel = (risk) => ({ medium: "Check this", high: "Important", blocked: "Not allowed" })[risk] || "Important";

  const sendToTab = async (message) => {
    if (!globalThis.chrome?.tabs || !state.tabId) throw new Error("No active website tab is available.");
    return chrome.tabs.sendMessage(state.tabId, message);
  };
  const resetHighlightedSourceButton = () => {
    if (state.highlightedSourceButton) {
      text(
        state.highlightedSourceButton,
        state.highlightedSourceButton.dataset.defaultLabel || "Show on original page ↗",
      );
      if (state.highlightedSourceButton.dataset.defaultAriaLabel) {
        state.highlightedSourceButton.setAttribute(
          "aria-label",
          state.highlightedSourceButton.dataset.defaultAriaLabel,
        );
      }
    }
    state.highlightedSourceButton = null;
  };

  const SCOPE_KEYS = ["controls_checked", "controls_left_out", "main_areas_seen", "region_candidates_considered", "regions_checked"];
  const isCountOnlyScope = (scope) => {
    if (!scope || typeof scope !== "object" || Array.isArray(scope)) return false;
    const keys = Object.keys(scope).sort();
    if (keys.length !== SCOPE_KEYS.length || keys.some((key, index) => key !== SCOPE_KEYS[index])) return false;
    if (!keys.every((key) => Number.isInteger(scope[key]) && scope[key] >= 0)) return false;
    return scope.regions_checked === 1
      && scope.region_candidates_considered >= 1
      && scope.main_areas_seen >= 1
      && scope.controls_checked <= 40;
  };

  const validProfileEvidence = (evidence) => {
    if (!hasExactKeys(evidence, [
      "status", "profile_id", "profile_version", "verifier_version", "fingerprint", "reason",
    ])) return false;
    if (evidence.status === "none") {
      return evidence.profile_id === null
        && evidence.profile_version === null
        && evidence.verifier_version === null
        && evidence.fingerprint === null
        && evidence.reason === "no-profile";
    }
    if (!['matched', 'drifted'].includes(evidence.status)
      || !compactProfileText(evidence.profile_id, 80)
      || !compactProfileText(evidence.profile_version, 32)
      || evidence.verifier_version !== PROFILE_VERIFIER_VERSION) return false;
    if (evidence.status === "matched") {
      return /^[0-9a-f]{16}$/.test(evidence.fingerprint) && evidence.reason === "profile-matched";
    }
    return evidence.fingerprint === null && [
      "profile_container_changed", "profile_container_outside_safe_region", "profile_anchor_changed",
      "profile_fingerprint_changed", "profile_recheck_changed",
    ].includes(evidence.reason);
  };
  const profileFromEvidence = (evidence) => {
    if (!validProfileEvidence(evidence) || evidence.status !== "matched" || !Array.isArray(state.profiles)) return null;
    const matches = state.profiles.filter((profile) => profile.profile_id === evidence.profile_id
      && profile.profile_version === evidence.profile_version
      && profile.verifier_version === evidence.verifier_version);
    return matches.length === 1 ? matches[0] : null;
  };
  const profileTestDate = (profile) => new Intl.DateTimeFormat("en-CA", {
    year: "numeric", month: "long", day: "numeric", timeZone: "UTC",
  }).format(new Date(profile.checked_at));
  const matchedTestedProfile = (
    sourceUrl,
    scope,
    capturedPageUrl = null,
    result = null,
    evidence = null,
    nowMs = Date.now(),
  ) => {
    const profile = profileFromEvidence(evidence);
    const currentTime = Number(nowMs);
    if (!profile
      || profile.verification_status !== "verified"
      || !Number.isFinite(currentTime)
      || currentTime < Date.parse(profile.checked_at)
      || currentTime >= Date.parse(profile.expires_at)
      || Object.values(profile.claims).some((claim) => claim !== false)
      || !PROFILE_SCOPE_KEYS.every((key) => scope?.[key] === profile.expected.scope_counts[key])) return null;
    if (typeof sourceUrl !== "string"
      || sourceUrl !== capturedPageUrl
      || result?.source_url !== sourceUrl) return null;
    const source = pageIdentity(sourceUrl);
    const captured = pageIdentity(capturedPageUrl);
    if (!source
      || !captured
      || source.origin !== captured.origin
      || source.path !== captured.path
      || captured.origin !== profile.page.origin
      || captured.path !== profile.page.path) return null;
    const semantics = profile.expected.step_semantics_by_mode[result?.mode];
    if (!Array.isArray(semantics)
      || result?.read_only !== true
      || result?.verification?.passed !== true
      || !Array.isArray(result.steps)
      || result.steps.length !== semantics.length) return null;
    const expectedControls = new Map(
      profile.expected.controls.map((control) => [control.accessible_name, control]),
    );
    const stepsMatch = result.steps.every((step, index) => {
      const expected = semantics[index];
      const expectedControl = expectedControls.get(expected.source_accessible_name);
      const sourceNameMatches = Array.isArray(step?.source_refs) && step.source_refs.some((reference) => (
        reference?.source_type === "page"
        && reference?.locator === step?.metadata?.source_selector
        && reference?.label === expected.source_accessible_name
      ));
      return expectedControl
        && step?.title === expected.title
        && step?.required === expected.required
        && step?.risk === expected.risk
        && step?.metadata?.source_kind === expected.source_kind
        && step?.metadata?.read_only === true
        && step?.action_id === null
        && Array.isArray(step?.choices)
        && step.choices.length === expected.choice_count
        && step.choices.every((choice, choiceIndex) => choice?.label === expectedControl.option_labels[choiceIndex])
        && sourceNameMatches;
    });
    return stepsMatch ? profile : null;
  };

  const trustLabelFor = (
    sourceUrl,
    scope,
    capturedPageUrl = null,
    result = null,
    evidence = null,
    nowMs = Date.now(),
  ) => {
    if (!isCountOnlyScope(scope)) return "Sample view — draft to check";
    try {
      const parsed = new URL(sourceUrl);
      if (SYNTHETIC_DEMO_HOSTS.has(parsed.hostname)) return "Made-up example — draft to check";
      const profile = matchedTestedProfile(sourceUrl, scope, capturedPageUrl, result, evidence, nowMs);
      if (profile) return `Tested on ${profileTestDate(profile)} — draft to check`;
    } catch { /* Keep the untested label. */ }
    return "Untested page — draft to check";
  };

  const trustNoteFor = (
    sourceUrl,
    scope,
    capturedPageUrl = null,
    result = null,
    evidence = null,
    nowMs = Date.now(),
  ) => {
    const label = trustLabelFor(sourceUrl, scope, capturedPageUrl, result, evidence, nowMs);
    const profile = matchedTestedProfile(sourceUrl, scope, capturedPageUrl, result, evidence, nowMs);
    if (profile && label.startsWith("Tested on")) return `Human Mode tested this exact page on ${profileTestDate(profile)}. Not approved by this website.`;
    if (label.startsWith("Untested page")) return "Not tested by Human Mode. Check this draft against the website.";
    return "Made-up example. It is not a public website test.";
  };

  const panelText = (value, max = 1000) => typeof value === "string"
    && value.length > 0
    && value.length <= max
    && value === value.trim()
    && !/[\u0000-\u001f\u007f]/.test(value);
  const sourceSelector = (value) => panelText(value, 1000);
  const stepKinds = new Set(["information", "decision", "document", "validation", "disclosure", "action", "support"]);
  const stepRisks = new Set(["low", "medium", "high", "blocked"]);

  const localSpeechVoice = () => {
    try {
      if (!globalThis.speechSynthesis || typeof globalThis.speechSynthesis.getVoices !== "function") return null;
      const voices = globalThis.speechSynthesis.getVoices().filter((voice) => voice?.localService === true);
      return voices.find((voice) => /^en(?:-|$)/i.test(voice.lang || "")) || voices[0] || null;
    } catch { return null; }
  };

  const speechChunks = (value, maxLength = 160) => {
    const normalized = String(value || "").replace(/\s+/g, " ").trim();
    if (!normalized) return [];
    const sentences = normalized.match(/[^.!?]+(?:[.!?]+|$)/g) || [normalized];
    const chunks = [];
    let current = "";
    const flush = () => {
      if (current) chunks.push(current);
      current = "";
    };
    const appendWord = (rawWord) => {
      let word = rawWord;
      while (word.length > maxLength) {
        flush();
        chunks.push(word.slice(0, maxLength));
        word = word.slice(maxLength);
      }
      if (!word) return;
      const combined = current ? `${current} ${word}` : word;
      if (combined.length <= maxLength) current = combined;
      else {
        flush();
        current = word;
      }
    };
    sentences.map((item) => item.trim()).filter(Boolean).forEach((sentence) => {
      const combined = current ? `${current} ${sentence}` : sentence;
      if (combined.length <= maxLength) {
        current = combined;
        return;
      }
      flush();
      sentence.split(/\s+/).filter(Boolean).forEach(appendWord);
      flush();
    });
    flush();
    return chunks;
  };

  const clearSpeechWatchdog = () => {
    if (state.speechWatchdog !== null) globalThis.clearTimeout?.(state.speechWatchdog);
    state.speechWatchdog = null;
  };

  const ownsSpeech = () => Boolean(
    state.speechUtterance || state.speechQueue.length || state.speechWatchdog !== null
  );

  const stopSpeech = (message = null) => {
    const ownedUtterance = state.speechUtterance;
    if (!ownsSpeech()) {
      if (message) updateSpeechControls(message);
      return false;
    }
    state.speechToken += 1;
    state.speechQueue = [];
    state.speechUtterance = null;
    clearSpeechWatchdog();
    if (ownedUtterance) {
      try { globalThis.speechSynthesis?.cancel(); } catch { /* The visible instructions remain available. */ }
    }
    updateSpeechControls(message);
    return true;
  };

  const clearOwnedHighlight = async () => {
    if (!state.highlightedSourceButton) return true;
    try {
      const response = await sendToTab({ type: "HM_CLEAR_HIGHLIGHT_V2" });
      if (!response?.ok) throw new Error("highlight-clear-failed");
      resetHighlightedSourceButton();
      setStatus("The highlight was removed from the original page.");
      return true;
    } catch {
      setStatus("Remove the page highlight before changing steps.", "error");
      return false;
    }
  };

  const speechReadyForVisibleStep = () => state.result?.mode === "clearstep"
    && !state.clearStepComplete
    && Boolean(elements.steps?.querySelector(".step-card"));

  const updateSpeechControls = (statusMessage = null) => {
    const isClearStep = state.result?.mode === "clearstep";
    if (elements.readStep) elements.readStep.hidden = !isClearStep;
    if (elements.stopReading) elements.stopReading.hidden = !isClearStep;
    if (elements.speechStatus) elements.speechStatus.hidden = !isClearStep;
    if (!isClearStep) return;
    const voice = localSpeechVoice();
    const speechAvailable = Boolean(voice) && typeof globalThis.SpeechSynthesisUtterance === "function";
    const canRead = speechAvailable && speechReadyForVisibleStep();
    const speechActive = ownsSpeech();
    if (elements.readStep) elements.readStep.disabled = !canRead || speechActive;
    if (elements.stopReading) elements.stopReading.disabled = !speechActive;
    if (statusMessage) text(elements.speechStatus, statusMessage);
    else if (!speechActive) {
      text(elements.speechStatus, speechAvailable
        ? (state.clearStepComplete ? "All steps were reviewed." : "Spoken instructions are ready.")
        : "Spoken instructions are unavailable on this computer. All instructions remain visible.");
    }
  };

  const narrationChunksForVisibleStep = () => {
    const card = elements.steps?.querySelector(".step-card");
    if (!card || state.result?.mode !== "clearstep" || state.clearStepComplete) return [];
    const parts = [
      card.querySelector(".step-title")?.textContent,
      card.querySelector(".step-prompt")?.textContent,
      card.querySelector(".complete-help")?.textContent,
      ...[...card.querySelectorAll(".choice-label")].map((node) => node.textContent),
      card.querySelector(".complete-consequence")?.textContent,
    ].filter((part) => panelText(part, 1000));
    return parts.flatMap((part) => speechChunks(part));
  };

  const finishSpeech = (token, message, cancelEngine = false) => {
    if (state.speechToken !== token) return;
    const ownedUtterance = state.speechUtterance;
    state.speechToken += 1;
    state.speechQueue = [];
    state.speechUtterance = null;
    clearSpeechWatchdog();
    if (cancelEngine && ownedUtterance) {
      try { globalThis.speechSynthesis?.cancel(); } catch { /* The complete wording remains visible. */ }
    }
    updateSpeechControls(message);
  };

  const speakNextSpeechChunk = (token, voice) => {
    if (state.speechToken !== token) return;
    const chunk = state.speechQueue.shift();
    if (!chunk) {
      finishSpeech(token, "Reading complete.");
      return;
    }
    const utterance = new globalThis.SpeechSynthesisUtterance(chunk);
    utterance.voice = voice;
    if (panelText(voice.lang, 40)) utterance.lang = voice.lang;
    utterance.rate = 0.95;
    utterance.onend = () => {
      if (state.speechToken !== token || state.speechUtterance !== utterance) return;
      clearSpeechWatchdog();
      state.speechUtterance = null;
      speakNextSpeechChunk(token, voice);
    };
    utterance.onerror = () => {
      if (state.speechToken !== token || state.speechUtterance !== utterance) return;
      finishSpeech(token, "Spoken instructions stopped. All instructions remain visible.");
    };
    state.speechUtterance = utterance;
    const wordCount = chunk.split(/\s+/).filter(Boolean).length;
    state.speechWatchdog = globalThis.setTimeout?.(() => {
      if (state.speechToken !== token || state.speechUtterance !== utterance) return;
      finishSpeech(token, "Spoken instructions stopped. All instructions remain visible.", true);
    }, Math.max(12000, wordCount * 1000)) ?? null;
    try { globalThis.speechSynthesis.speak(utterance); }
    catch {
      finishSpeech(token, "Spoken instructions stopped. All instructions remain visible.");
    }
  };

  const readVisibleStep = () => {
    const voice = localSpeechVoice();
    const chunks = narrationChunksForVisibleStep();
    if (!voice || !chunks.length || typeof globalThis.SpeechSynthesisUtterance !== "function") {
      updateSpeechControls("Spoken instructions are unavailable on this computer. All instructions remain visible.");
      return;
    }
    stopSpeech();
    const token = state.speechToken + 1;
    state.speechToken = token;
    state.speechQueue = [...chunks];
    updateSpeechControls("Reading this step aloud.");
    speakNextSpeechChunk(token, voice);
  };

  const clearResult = async () => {
    stopSpeech();
    if (state.highlightedSourceButton && state.tabId) {
      try { await sendToTab({ type: "HM_CLEAR_HIGHLIGHT_V2" }); } catch { /* The old page may no longer exist. */ }
    }
    state.result = null;
    state.scope = null;
    state.profileEvidence = null;
    state.tabId = null;
    state.highlightedSourceButton = null;
    state.activeStepIndex = 0;
    state.clearStepComplete = false;
    state.stepTransitioning = false;
    elements.steps.replaceChildren();
    elements.warnings.replaceChildren();
    elements.warningBox.hidden = true;
    if (elements.reviewComplete) elements.reviewComplete.hidden = true;
    for (const control of [elements.stepProgress, elements.stepAnnouncement, elements.stepBack, elements.stepNext,
      elements.readStep, elements.stopReading, elements.speechStatus]) {
      if (control) control.hidden = true;
    }
    elements.result.hidden = true;
    elements.empty.hidden = false;
  };

  const visibleElement = (node) => {
    if (!node || node.hidden) return false;
    const style = getComputedStyle(node);
    const bounds = node.getBoundingClientRect();
    return style.display !== "none"
      && style.visibility !== "hidden"
      && style.opacity !== "0"
      && bounds.width > 0
      && bounds.height > 0;
  };

  const recordRenderReceipt = async (result) => {
    if (!globalThis.chrome?.storage?.session || !Number.isInteger(state.tabId)) return;
    try {
      const activeAnimations = elements.result?.getAnimations?.() || [];
      await Promise.allSettled(activeAnimations.map((animation) => animation.finished));
      const expectedStepCount = Array.isArray(result?.steps) ? result.steps.length : 0;
      const renderedCards = [...(elements.steps?.querySelectorAll(".step-card") || [])];
      const visibleCards = renderedCards.filter(visibleElement);
      const completePanelVisible = visibleElement(elements.reviewComplete);
      const presentationReady = result?.mode === "clearstep"
        ? ((state.clearStepComplete && visibleCards.length === 0 && completePanelVisible)
          || (!state.clearStepComplete && visibleCards.length === 1 && !completePanelVisible))
        : visibleCards.length === expectedStepCount && !completePanelVisible;
      if (!visibleElement(elements.result) || !presentationReady || expectedStepCount === 0) return;
      const key = "humanModeRenderReceipt";
      const stored = await chrome.storage.session.get(key);
      const previousCount = stored[key]?.renderCount;
      await chrome.storage.session.set({
        [key]: {
          tabId: state.tabId,
          mode: result?.mode,
          stepCount: expectedStepCount,
          renderCount: Number.isInteger(previousCount) ? previousCount + 1 : 1,
          trustLabel: elements.verified?.textContent?.trim() || "",
          trustNote: elements.trustNote?.textContent?.trim() || "",
          regionsChecked: state.scope?.regions_checked,
          mainAreasSeen: state.scope?.main_areas_seen,
          regionCandidatesConsidered: state.scope?.region_candidates_considered,
          controlsChecked: state.scope?.controls_checked,
          controlsLeftOut: state.scope?.controls_left_out,
        },
      });
    } catch { /* A test receipt must never block a usable result. */ }
  };

  const toggleSourceHighlight = async (button, selector, sourceLabel, choice = false) => {
    try {
      if (state.highlightedSourceButton === button) {
        const cleared = await sendToTab({ type: "HM_CLEAR_HIGHLIGHT_V2" });
        if (cleared?.ok) {
          resetHighlightedSourceButton();
          setStatus("The highlight was removed from the original page.");
          return;
        }
      }
      const response = await sendToTab({ type: "HM_HIGHLIGHT_V2", selector });
      if (response?.ok) {
        resetHighlightedSourceButton();
        text(button, "Remove highlight");
        button.setAttribute("aria-label", `Remove the highlight from ${sourceLabel}`);
        state.highlightedSourceButton = button;
        setStatus(choice
          ? "The matching choice is highlighted on the original page."
          : "The matching item is highlighted on the original page.");
      } else setStatus(response?.reason || `The matching ${choice ? "choice" : "item"} could not be highlighted.`);
    } catch { setStatus(`The matching ${choice ? "choice" : "item"} could not be highlighted.`, "error"); }
  };

  const makeStepCard = (step, extraClass = "", showPageRequests = false) => {
    const card = make("article", `step-card${extraClass ? ` ${extraClass}` : ""}`);
    card.id = `human-mode-${step.id}`;
    card.dataset.stepId = step.id;
    card.dataset.stepPosition = String(step.step_number);
    card.tabIndex = -1;
    const meta = make("div", "step-meta");
    meta.append(make("span", "step-position", `Step ${step.step_number}`));
    meta.append(make("span", "kind-tag", kindLabel(step.metadata.source_kind)));
    if (step.required) meta.append(make("span", "required-tag", "Required"));
    if (step.metadata.source_kind === "action") {
      meta.append(make("span", "kind-tag action-location-tag", "On original website"));
    } else if (!step.required) meta.append(make("span", "optional-tag", "Optional"));
    if (["medium", "high", "blocked"].includes(step.risk)) meta.append(make("span", "risk-tag", importanceLabel(step.risk)));
    const title = make("h3", "step-title", step.title);
    const prompt = make("p", "step-prompt", step.prompt);
    card.append(meta, title, prompt);
    if (step.help_text) card.append(make("p", "complete-help", step.help_text));
    const displayedChoiceLabels = [];
    if (step.choices.length) {
      const choices = make("ul", "choice-list");
      step.choices.forEach((choice) => {
        const required = choice.metadata?.required === true ? " — required" : "";
        const choiceLabel = `${choice.label}${required}`;
        displayedChoiceLabels.push(choiceLabel);
        const item = make("li", "choice-item");
        item.append(make("span", "choice-label", choiceLabel));
        const choiceSelector = choice.metadata?.source_selector;
        if (choiceSelector) {
          const showChoice = make("button", "choice-source-button", "Show on page");
          showChoice.type = "button";
          showChoice.dataset.defaultLabel = "Show on page";
          showChoice.dataset.defaultAriaLabel = `Show ${choice.label} on original page`;
          showChoice.setAttribute("aria-label", showChoice.dataset.defaultAriaLabel);
          showChoice.addEventListener("click", () => toggleSourceHighlight(showChoice, choiceSelector, choice.label, true));
          item.append(showChoice);
        }
        choices.append(item);
      });
      card.append(choices);
    }
    const alreadyVisible = new Set([step.title, step.prompt, step.help_text, ...displayedChoiceLabels].filter(Boolean));
    if (step.consequence && !alreadyVisible.has(step.consequence)) {
      card.append(make("p", "consequence complete-consequence", step.consequence));
    }
    if (showPageRequests) {
      const seenRequests = new Set();
      step.data_disclosed.forEach((item) => {
        const requestText = `This page asks for: ${item}.`;
        if (!alreadyVisible.has(item) && !seenRequests.has(requestText)) {
          card.append(make("p", "trust-page-request", requestText));
          seenRequests.add(requestText);
        }
      });
    }
    const source = make("button", "source-button", "Show on original page ↗");
    source.type = "button";
    source.dataset.defaultLabel = "Show on original page ↗";
    source.dataset.defaultAriaLabel = `Show ${step.title} on original page`;
    source.setAttribute("aria-label", source.dataset.defaultAriaLabel);
    source.addEventListener("click", () => toggleSourceHighlight(
      source, step.metadata.source_selector, step.title, false,
    ));
    card.append(source);
    return card;
  };

  const appendStepGroup = (className, title, steps, modifier = "", cardClass = "", showPageRequests = false) => {
    if (!steps.length) return;
    const group = make("section", `${className}${modifier ? ` ${modifier}` : ""}`);
    const heading = make("h3", `${className}-title`, title);
    heading.id = `${className}-${title.toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "")}`;
    group.setAttribute("aria-labelledby", heading.id);
    group.append(heading);
    steps.forEach((step) => group.append(makeStepCard(step, cardClass, showPageRequests)));
    elements.steps.append(group);
  };

  const renderClearStep = (result) => {
    const total = result.steps.length;
    elements.steps.replaceChildren();
    for (const control of [elements.stepProgress, elements.stepAnnouncement, elements.stepBack, elements.stepNext,
      elements.readStep, elements.stopReading, elements.speechStatus]) {
      if (control) control.hidden = false;
    }
    if (state.clearStepComplete) {
      text(elements.stepProgress, `Review complete · ${total} ${total === 1 ? "step" : "steps"} reviewed`);
      text(elements.stepAnnouncement, "Review complete. Continue on the original website.");
      if (elements.reviewComplete) elements.reviewComplete.hidden = false;
      if (elements.stepBack) elements.stepBack.disabled = false;
      if (elements.stepNext) {
        elements.stepNext.disabled = true;
        text(elements.stepNext, "Review complete");
      }
      updateSpeechControls();
      return;
    }
    if (elements.reviewComplete) elements.reviewComplete.hidden = true;
    const index = Math.min(Math.max(state.activeStepIndex, 0), total - 1);
    state.activeStepIndex = index;
    const step = result.steps[index];
    text(elements.stepProgress, `Step ${index + 1} of ${total}`);
    text(elements.stepAnnouncement, `Step ${index + 1} of ${total}. ${step.title}`);
    if (elements.stepBack) elements.stepBack.disabled = index === 0;
    if (elements.stepNext) {
      elements.stepNext.disabled = false;
      text(elements.stepNext, index === total - 1 ? "Finish review" : "Next");
    }
    elements.steps.append(makeStepCard(step, "is-current"));
    updateSpeechControls();
  };

  const renderSteps = (result) => {
    elements.steps.replaceChildren();
    if (elements.reviewComplete) elements.reviewComplete.hidden = true;
    if (result.mode === "clearstep") {
      renderClearStep(result);
      return;
    }
    for (const control of [elements.stepProgress, elements.stepAnnouncement, elements.stepBack, elements.stepNext,
      elements.readStep, elements.stopReading, elements.speechStatus]) {
      if (control) control.hidden = true;
    }
    if (result.mode === "focus") {
      const startHere = result.steps.filter((step) => step.required
        || step.risk !== "low"
        || step.metadata.source_kind === "action");
      const moreFromPage = result.steps.filter((step) => !startHere.includes(step));
      appendStepGroup("focus-group", "Start here", startHere);
      appendStepGroup("focus-group", "More from this page", moreFromPage, "supporting-context", "focus-context");
      return;
    }
    const whatCouldHappen = result.steps.filter((step) => step.metadata.source_kind === "disclosure"
      || (step.consequence && ![step.title, step.prompt, step.help_text, ...step.choices.map((choice) => choice.label)]
        .filter(Boolean).includes(step.consequence)));
    const checkFirst = result.steps.filter((step) => !whatCouldHappen.includes(step)
      && (step.required || step.risk !== "low" || ["action", "document"].includes(step.metadata.source_kind)));
    const other = result.steps.filter((step) => !whatCouldHappen.includes(step) && !checkFirst.includes(step));
    appendStepGroup("trust-group", "Check first", checkFirst, "", "", true);
    appendStepGroup("trust-group", "What could happen", whatCouldHappen, "consequences", "trust-consequence", true);
    appendStepGroup("trust-group", "Other page items", other, "optional", "trust-optional", true);
  };

  const moveClearStep = async (direction) => {
    if (state.stepTransitioning || state.result?.mode !== "clearstep" || ![-1, 1].includes(direction)) return;
    if ((!state.clearStepComplete && direction < 0 && state.activeStepIndex === 0)
      || (state.clearStepComplete && direction > 0)) return;
    state.stepTransitioning = true;
    if (elements.stepBack) elements.stepBack.disabled = true;
    if (elements.stepNext) elements.stepNext.disabled = true;
    stopSpeech();
    const highlightCleared = await clearOwnedHighlight();
    if (!highlightCleared) {
      state.stepTransitioning = false;
      renderClearStep(state.result);
      return;
    }
    if (state.clearStepComplete) {
      state.clearStepComplete = false;
      state.activeStepIndex = state.result.steps.length - 1;
    } else if (direction > 0 && state.activeStepIndex === state.result.steps.length - 1) {
      state.clearStepComplete = true;
    } else {
      state.activeStepIndex += direction;
    }
    renderClearStep(state.result);
    state.stepTransitioning = false;
    const focusTarget = state.clearStepComplete ? elements.stepBack : elements.steps.querySelector(".step-card");
    try { focusTarget?.focus({ preventScroll: true }); } catch { focusTarget?.focus?.(); }
  };

  const renderResult = (
    result,
    scope = null,
    capturedPageUrl = null,
    profileEvidence = null,
    nowMs = Date.now(),
  ) => {
    if (!isSafeReadOnlyResult(result, result?.mode, capturedPageUrl || result?.source_url)
      || !(capturedPageUrl === null || (panelText(capturedPageUrl, 2000) && pageIdentity(capturedPageUrl)))) {
      stopSpeech();
      setStatus(UNSAFE_RESULT_MESSAGE, "error");
      return false;
    }
    stopSpeech();
    state.result = result;
    state.scope = scope;
    state.profileEvidence = validProfileEvidence(profileEvidence) ? profileEvidence : null;
    state.activeStepIndex = 0;
    state.clearStepComplete = false;
    state.stepTransitioning = false;
    elements.empty.hidden = true;
    elements.result.hidden = false;
    elements.result.dataset.mode = result.mode;
    elements.result.classList.remove("mode-clearstep", "mode-focus", "mode-trust");
    elements.result.classList.add(`mode-${result.mode}`);
    text(elements.modeDescription, ({
      clearstep: "One page item at a time. Use Back and Next to review the whole path.",
      focus: "Start with the main page items. Supporting details stay visible below.",
      trust: "See what needs attention, what the page asks for, and what could happen.",
    })[result.mode]);
    text(elements.sourceHost, hostFrom(capturedPageUrl || result.source_url));
    text(elements.resultGoal, result.goal);
    text(elements.resultSummary, `${result.steps.length} steps from this page · ${result.extraction.required_controls} required · ${result.extraction.optional_controls} optional`);
    text(elements.trustNote, trustNoteFor(
      result.source_url, scope, capturedPageUrl, result, state.profileEvidence, nowMs,
    ));
    if (isCountOnlyScope(scope)) {
      text(elements.scopeSummary, `One part of this page was checked · ${itemCount(scope.controls_checked)} ${scope.controls_checked === 1 ? "was" : "were"} included · ${itemCount(scope.controls_left_out, true)} ${scope.controls_left_out === 1 ? "was" : "were"} left out`);
    } else {
      text(elements.scopeSummary, "Sample view · no live page was checked");
    }
    const passed = result.verification.checks.filter((check) => check.passed).length;
    const total = result.verification.checks.length;
    text(elements.verified, result.verification.passed
      ? trustLabelFor(result.source_url, scope, capturedPageUrl, result, state.profileEvidence, nowMs)
      : "Check needed");
    elements.verified.classList.toggle("failed", !result.verification.passed);
    elements.proof.replaceChildren(
      make("span", "", `${passed}/${total} page checks passed`),
      make("span", "", "0 field values read"),
      make("span", "", "0 website actions used"),
      make("span", "", `${result.extraction.source_links} page matches`),
    );
    renderSteps(result);
    elements.warnings.replaceChildren();
    (result.warnings || []).forEach((warning) => elements.warnings.append(make("li", "", warning)));
    elements.warningBox.hidden = !(result.warnings || []).length;
    setStatus("Your draft view is ready. Check it against the original page.", "success");
    return true;
  };

  const activeTab = async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) throw new UserMessage("Open a normal website first.");
    let pageLocation;
    if (tab.url) {
      const parsed = new URL(tab.url);
      pageLocation = { protocol: parsed.protocol, origin: parsed.origin };
    } else {
      const stored = await chrome.storage.session.get("humanModeActivePage");
      const remembered = stored.humanModeActivePage;
      if (remembered?.tabId === tab.id && remembered.origin) {
        const parsed = new URL(remembered.origin);
        pageLocation = { protocol: parsed.protocol, origin: parsed.origin };
      }
    }
    if (!pageLocation) throw new UserMessage("Open Human Mode from the toolbar on this page, then try again.");
    if (!["http:", "https:"].includes(pageLocation?.protocol) || !pageLocation?.origin) {
      throw new UserMessage("Open a normal website first.");
    }
    return { ...tab, originPattern: `${pageLocation.origin}/*` };
  };

  const captureCurrentPage = async (selectedMode) => {
    const tab = await activeTab();
    state.tabId = tab.id;
    const alreadyGranted = await chrome.permissions.contains({ origins: [tab.originPattern] });
    if (!alreadyGranted) {
      const granted = await chrome.permissions.request({ origins: [tab.originPattern] });
      if (!granted) throw new UserMessage("Page access was not allowed. Human Mode read nothing.");
    }
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    let contentStatus;
    try {
      contentStatus = await chrome.tabs.sendMessage(tab.id, { type: "HM_STATUS_V2" });
    } catch {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "content_protocol_mismatch");
    }
    if (!hasExactKeys(contentStatus, ["ok", "protocol", "adapter", "snapshot"])
      || contentStatus.ok !== true
      || contentStatus.protocol !== CONTENT_PROTOCOL
      || contentStatus.adapter !== CONTRACT_VERSIONS.adapter
      || contentStatus.snapshot !== CONTRACT_VERSIONS.snapshot) {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "content_protocol_mismatch");
    }
    if (!Array.isArray(state.profiles)) {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "profile_registry_mismatch");
    }
    const response = await chrome.tabs.sendMessage(tab.id, {
      type: "HM_CAPTURE_PAGE_V2",
      profiles: state.profiles,
      mode: selectedMode,
    });
    if (!response?.ok || !response.snapshot) {
      const message = ({
        no_main_task_region: "Human Mode could not find one clear task in the main part of this page. Nothing was sent.",
        no_clear_task_region: "Human Mode could not find one clear, labelled task on this page. Nothing was sent.",
        ambiguous_task_regions: "This page has more than one possible task. Human Mode stopped so it would not mix them. Nothing was sent.",
        unnamed_task_controls: "One page item has no clear label. Human Mode stopped before reading the task. Nothing was sent.",
        unsupported_shadow_controls: "Part of this task is inside a page section Human Mode cannot check safely yet. Human Mode stopped before reading the task. Nothing was sent.",
        ambiguous_label_reference: "One page item points to more than one label. Human Mode stopped so it would not guess. Nothing was sent.",
        ambiguous_task_buttons: "More than one website button has the same name. Human Mode stopped so it would not guess. Nothing was sent.",
        ambiguous_control_identity: "Two page items look the same, so Human Mode cannot keep a safe link to each one. Human Mode stopped before reading the task. Nothing was sent.",
        ambiguous_control_group: "These choices contain more than one question. Human Mode stopped so it would not mix them together. Nothing was sent.",
        task_region_too_large: "This task has too many page items to check safely at once. Human Mode stopped before reading it. Nothing was sent.",
        source_link_too_deep: "One page item could not be matched safely. Human Mode stopped before reading the task. Nothing was sent.",
        invalid_profile_registry: "Human Mode could not use its saved page checks. Nothing was sent.",
        ambiguous_profile_target: "Human Mode found more than one saved check for this page. Nothing was sent.",
      })[response?.code] || "Human Mode could not read this page safely. Nothing was sent.";
      throw new UserMessage(message);
    }
    if (!hasExactKeys(response, ["ok", "snapshot", "scope", "profile"])
      || response.ok !== true
      || !validProfileEvidence(response.profile)) {
      throw new UserMessage("Human Mode stopped because the page check was incomplete. Nothing was sent.");
    }
    if (response.snapshot.schema_version !== CONTRACT_VERSIONS.snapshot) {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "snapshot_version_mismatch");
    }
    if (!isCountOnlyScope(response.scope)) {
      throw new UserMessage("Human Mode stopped because the page check was incomplete. Nothing was sent.");
    }
    return { snapshot: response.snapshot, scope: response.scope, profile: response.profile };
  };

  const isNonNegativeInteger = (value) => Number.isInteger(value) && value >= 0;

  const validRenderedSourceRef = (reference) => reference
    && typeof reference === "object"
    && !Array.isArray(reference)
    && panelText(reference.id, 240)
    && panelText(reference.label, 500)
    && reference.source_type === "page"
    && sourceSelector(reference.locator)
    && panelText(reference.excerpt, 1000);

  const validRenderedChoice = (choice, sourceRefs) => {
    if (!choice
      || typeof choice !== "object"
      || Array.isArray(choice)
      || !panelText(choice.label, 500)
      || !choice.metadata
      || typeof choice.metadata !== "object"
      || Array.isArray(choice.metadata)) return false;
    if (Object.hasOwn(choice.metadata, "required") && typeof choice.metadata.required !== "boolean") return false;
    if (!Object.hasOwn(choice.metadata, "source_selector")) return true;
    return sourceSelector(choice.metadata.source_selector)
      && choice.metadata.read_only === true
      && sourceRefs.some((reference) => reference.locator === choice.metadata.source_selector);
  };

  const validRenderedStep = (step, index) => {
    const readOnlyAuthority = step && step.action_id === null
      && step.metadata?.read_only === true
      && typeof step.metadata?.source_selector === "string";
    if (!step
      || typeof step !== "object"
      || Array.isArray(step)
      || !/^[A-Za-z0-9][A-Za-z0-9._:-]{0,239}$/.test(step.id)
      || step.step_number !== index + 1
      || typeof step.title !== "string"
      || !panelText(step.title, 500)
      || typeof step.prompt !== "string"
      || !panelText(step.prompt, 1000)
      || !(step.help_text === null || panelText(step.help_text, 1000))
      || !(step.consequence === null || panelText(step.consequence, 1000))
      || typeof step.required !== "boolean"
      || !stepRisks.has(step.risk)
      || !Array.isArray(step.choices)
      || step.choices.length > 80
      || !Array.isArray(step.data_disclosed)
      || step.data_disclosed.length > 40
      || !step.data_disclosed.every((item) => panelText(item, 500))
      || !readOnlyAuthority
      || !sourceSelector(step.metadata.source_selector)
      || !stepKinds.has(step.metadata.source_kind)
      || step.metadata.presentation_order !== index + 1
      || !Array.isArray(step.source_refs)
      || step.source_refs.length < 1
      || step.source_refs.length > 81
      || !step.source_refs.every(validRenderedSourceRef)
      || !step.source_refs.some((reference) => reference.locator === step.metadata.source_selector)
      || !step.choices.every((choice) => validRenderedChoice(choice, step.source_refs))) return false;
    return true;
  };

  const isSafeReadOnlyResult = (result, selectedMode, sourceUrl) => result
    && typeof result === "object"
    && !Array.isArray(result)
    && typeof result.goal === "string"
    && panelText(result.goal, 500)
    && ["clearstep", "focus", "trust"].includes(selectedMode)
    && result.mode === selectedMode
    && result.source_url === sourceUrl
    && panelText(result.source_url, 2000)
    && result.read_only === true
    && result.compiler === "deterministic-live"
    && result.privacy?.values_transmitted === false
    && result.verification?.passed === true
    && Array.isArray(result.verification?.checks)
    && result.verification.checks.length > 0
    && result.verification.checks.length <= 32
    && result.verification.checks.every((check) => check
      && typeof check === "object"
      && !Array.isArray(check)
      && check.passed === true)
    && isNonNegativeInteger(result.extraction?.required_controls)
    && isNonNegativeInteger(result.extraction?.optional_controls)
    && isNonNegativeInteger(result.extraction?.source_links)
    && Array.isArray(result.warnings)
    && result.warnings.length <= 32
    && result.warnings.every((warning) => panelText(warning, 1000))
    && Array.isArray(result.steps)
    && result.steps.length > 0
    && result.steps.length <= 40
    && result.steps.every(validRenderedStep)
    && new Set(result.steps.map((step) => step.id)).size === result.steps.length
    && result.extraction.required_controls + result.extraction.optional_controls === result.steps.length
    && result.extraction.source_links === result.steps.reduce((count, step) => count + step.source_refs.length, 0);

  const compileSnapshot = async (snapshot, selectedMode, userGoal) => {
    const response = await fetch(`${state.serviceAddress}/api/extension/v1/compile`, {
      method: "POST",
      headers: { accept: "application/json", "content-type": "application/json" },
      cache: "no-store",
      redirect: "error",
      body: JSON.stringify({
        versions: CONTRACT_VERSIONS,
        request: { page: snapshot, mode: selectedMode, user_goal: userGoal || null },
      }),
    });
    if (response.status === 409) {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "runtime_version_mismatch");
    }
    if (!response.ok) throw new UserMessage(COMPILE_FAILURE_MESSAGE, "compile_rejected");
    const envelope = await readContractJson(response);
    if (!hasExactKeys(envelope, ["versions", "result"]) || !versionsMatch(envelope.versions)) {
      throw new UserMessage(VERSION_MISMATCH_MESSAGE, "result_version_mismatch");
    }
    if (!isSafeReadOnlyResult(envelope.result, selectedMode, snapshot.url)) {
      throw new UserMessage(UNSAFE_RESULT_MESSAGE, "unsafe_compile_result");
    }
    return envelope.result;
  };

  const recheckCapturedProfile = async (captureEvidence, selectedMode) => {
    const matchedProfile = profileFromEvidence(captureEvidence);
    const requestedProfile = captureEvidence?.status === "matched" ? matchedProfile : null;
    try {
      const response = await sendToTab({
        type: "HM_VERIFY_PROFILE_V2",
        profile: requestedProfile,
        mode: selectedMode,
        fingerprint: requestedProfile ? captureEvidence.fingerprint : null,
      });
      if (!hasExactKeys(response, ["ok", "profile"])
        || response.ok !== true
        || !validProfileEvidence(response.profile)) throw new Error("profile-recheck-failed");
      if (!requestedProfile) return captureEvidence;
      if (response.profile.status === "matched"
        && response.profile.profile_id === captureEvidence.profile_id
        && response.profile.profile_version === captureEvidence.profile_version
        && response.profile.verifier_version === captureEvidence.verifier_version
        && response.profile.fingerprint === captureEvidence.fingerprint) return response.profile;
    } catch { /* A failed recheck can only remove the tested label. */ }
    if (captureEvidence?.status !== "matched") return captureEvidence;
    return {
      status: "drifted",
      profile_id: captureEvidence.profile_id,
      profile_version: captureEvidence.profile_version,
      verifier_version: captureEvidence.verifier_version,
      fingerprint: null,
      reason: "profile_recheck_changed",
    };
  };

  const compile = async () => {
    stopSpeech();
    elements.compile.disabled = true;
    try {
      if (!await checkBackend()) {
        setStatus("Start the local Human Mode app before making this view. Nothing was read.", "error");
        return;
      }
      const selectedMode = mode();
      if (!state.capabilities?.supported_modes?.includes(selectedMode)) {
        throw new UserMessage(VERSION_MISMATCH_MESSAGE, "unsupported_runtime_mode");
      }
      await clearResult();
      setStatus("Reading visible text and labels in one part of the page…");
      const { snapshot, scope, profile } = await captureCurrentPage(selectedMode);
      setStatus("Checking each item against the page…");
      const result = await compileSnapshot(snapshot, selectedMode, elements.goal.value.trim());
      const checkedProfile = await recheckCapturedProfile(profile, selectedMode);
      renderResult(result, scope, snapshot.url, checkedProfile);
      await recordRenderReceipt(result);
    } catch (error) {
      setStatus(error instanceof UserMessage ? error.message : COMPILE_FAILURE_MESSAGE, "error");
    } finally { elements.compile.disabled = false; }
  };

  const loadBackend = async () => {
    try {
      if (globalThis.chrome?.storage?.local) {
        const stored = await chrome.storage.local.get(SERVICE_ADDRESS_KEY);
        state.serviceAddress = normalizeLoopbackServiceAddress(stored[SERVICE_ADDRESS_KEY] || DEFAULT_SERVICE_ADDRESS);
      } else {
        state.serviceAddress = normalizeLoopbackServiceAddress(localStorage.getItem(SERVICE_ADDRESS_KEY) || DEFAULT_SERVICE_ADDRESS);
      }
    } catch { /* Keep deterministic localhost default. */ }
    elements.backend.value = state.serviceAddress;
  };

  const saveBackend = async () => {
    try {
      const candidate = normalizeLoopbackServiceAddress(elements.backend.value);
      state.serviceAddress = candidate;
      elements.backend.value = candidate;
      if (globalThis.chrome?.storage?.local) await chrome.storage.local.set({ [SERVICE_ADDRESS_KEY]: candidate });
      else localStorage.setItem(SERVICE_ADDRESS_KEY, candidate);
      const connected = await checkBackend();
      setStatus(connected ? "Local app address saved and connected." : "Local app address saved, but the app is not available.", connected ? "success" : "error");
    } catch (error) {
      setStatus(error instanceof UserMessage ? error.message : LOCAL_ADDRESS_MESSAGE, "error");
    }
  };

  elements.compile?.addEventListener("click", compile);
  elements.saveBackend?.addEventListener("click", saveBackend);
  elements.stepBack?.addEventListener("click", () => moveClearStep(-1));
  elements.stepNext?.addEventListener("click", () => moveClearStep(1));
  elements.readStep?.addEventListener("click", readVisibleStep);
  elements.stopReading?.addEventListener("click", () => {
    stopSpeech("Reading stopped. All instructions remain visible.");
    updateSpeechControls("Reading stopped. All instructions remain visible.");
  });
  document.querySelectorAll("input[name='mode']").forEach((input) => input.addEventListener("change", () => {
    stopSpeech();
    if (state.result) setStatus("View changed. Choose Make my view again to update this page.");
  }));
  document.addEventListener("keydown", (event) => {
    if (state.result?.mode !== "clearstep" || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    if (event.target?.closest?.("a, button, input, select, textarea, [contenteditable='true']")) return;
    event.preventDefault();
    void moveClearStep(event.key === "ArrowLeft" ? -1 : 1);
  });
  if (typeof globalThis.speechSynthesis?.addEventListener === "function") {
    globalThis.speechSynthesis.addEventListener("voiceschanged", updateSpeechControls);
  }
  globalThis.addEventListener?.("pagehide", () => stopSpeech());

  window.HumanModePanel = Object.freeze({
    renderResult,
    setStatus,
    clearResult,
    checkBackend,
    isCountOnlyScope,
    trustLabelFor,
    trustNoteFor,
    matchedTestedProfile,
    validProfileEnvelope,
    validProfileEvidence,
    isSafeReadOnlyResult,
    normalizeLoopbackServiceAddress,
    versionsMatch,
  });
  loadBackend().then(async () => {
    try {
      await checkBackend();
    } catch (error) {
      setStatus(error instanceof UserMessage ? error.message : "The local Human Mode app is not available.", "error");
    }
  });
})();
