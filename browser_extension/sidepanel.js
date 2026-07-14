(() => {
  class UserMessage extends Error {}
  const $ = (selector) => document.querySelector(selector);
  const state = { result: null, scope: null, tabId: null, backend: "http://127.0.0.1:8000", backendConnected: null, highlightedSourceButton: null };
  const elements = {
    compile: $("#compileButton"), status: $("#statusText"), empty: $("#emptyStage"), result: $("#resultPanel"),
    goal: $("#goalInput"), backend: $("#backendInput"), saveBackend: $("#saveBackendButton"),
    sourceHost: $("#sourceHost"), resultGoal: $("#resultGoal"), resultSummary: $("#resultSummary"), scopeSummary: $("#scopeSummary"),
    trustNote: $("#trustNote"),
    verified: $("#verifiedPill"), proof: $("#proofStrip"), steps: $("#stepList"),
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
    };
    state.backendConnected = connection === "connected" ? true : connection === "offline" ? false : null;
    if (elements.runtime) elements.runtime.dataset.connection = connection;
    text(elements.runtimeText, messages[connection] || messages.checking);
  };
  const checkBackend = async () => {
    setRuntimeState("checking");
    try {
      const response = await fetch(`${state.backend.replace(/\/$/, "")}/api/health`, {
        method: "GET",
        headers: { accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Local app unavailable");
      setRuntimeState("connected");
      return true;
    } catch {
      setRuntimeState("offline");
      return false;
    }
  };
  const hostFrom = (url) => { try { return new URL(url).host; } catch { return "Original website"; } };
  const itemCount = (count, other = false) => `${count} ${other ? "other " : ""}page ${count === 1 ? "item" : "items"}`;
  const TESTED_PUBLIC_PAGE = Object.freeze({
    url: "https://www.bankofcanada.ca/rates/exchange/currency-converter/",
    testedOn: "2026-07-13",
    testedOnDisplay: "July 13, 2026",
    checkedAt: Date.parse("2026-07-13T07:05:12Z"),
    expiresAt: Date.parse("2026-07-27T07:05:12Z"),
    controlCount: 6,
    scopeCounts: Object.freeze({
      regions_checked: 1,
      main_areas_seen: 1,
      region_candidates_considered: 1,
      controls_checked: 6,
      controls_left_out: 4,
    }),
    stepTitlesByMode: Object.freeze({
      clearstep: Object.freeze(["Amount", "From", "Switch currencies", "To", "Select date range", "Convert"]),
      focus: Object.freeze(["Amount", "From", "Switch currencies", "To", "Select date range", "Convert"]),
      trust: Object.freeze(["Review: Switch currencies", "Review: Convert", "Amount", "From", "To", "Select date range"]),
    }),
  });
  const SYNTHETIC_DEMO_HOSTS = new Set(["localhost", "127.0.0.1", "northstar.test", "services.example.test", "demo.local"]);
  const normalizedPageUrl = (url) => {
    try {
      const parsed = new URL(url);
      parsed.search = "";
      parsed.hash = "";
      parsed.pathname = `${parsed.pathname.replace(/\/+$/, "")}/`;
      return parsed.toString();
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

  const matchesTestedPageFingerprint = (result, scope, nowMs = Date.now()) => {
    const expectedTitles = TESTED_PUBLIC_PAGE.stepTitlesByMode[result?.mode];
    const currentTime = Number(nowMs);
    if (!Number.isFinite(currentTime)
      || currentTime < TESTED_PUBLIC_PAGE.checkedAt
      || currentTime >= TESTED_PUBLIC_PAGE.expiresAt) return false;
    if (!expectedTitles
      || result?.read_only !== true
      || result?.verification?.passed !== true
      || scope?.controls_checked !== TESTED_PUBLIC_PAGE.controlCount
      || Object.entries(TESTED_PUBLIC_PAGE.scopeCounts).some(([key, value]) => scope?.[key] !== value)
      || !Array.isArray(result?.steps)
      || result.steps.length !== TESTED_PUBLIC_PAGE.controlCount) return false;
    return result.steps.every((step, index) => step?.title === expectedTitles[index]);
  };

  const trustLabelFor = (sourceUrl, scope, capturedPageUrl = null, result = null, nowMs = Date.now()) => {
    if (!isCountOnlyScope(scope)) return "Sample view — draft to check";
    try {
      const parsed = new URL(sourceUrl);
      if (SYNTHETIC_DEMO_HOSTS.has(parsed.hostname)) return "Made-up example — draft to check";
      const normalizedSource = normalizedPageUrl(sourceUrl);
      const normalizedCapture = normalizedPageUrl(capturedPageUrl);
      if (normalizedSource === normalizedCapture
        && normalizedCapture === TESTED_PUBLIC_PAGE.url
        && matchesTestedPageFingerprint(result, scope, nowMs)) {
        return `Tested on ${TESTED_PUBLIC_PAGE.testedOnDisplay} — draft to check`;
      }
    } catch { /* Keep the untested label. */ }
    return "Untested page — draft to check";
  };

  const trustNoteFor = (sourceUrl, scope, capturedPageUrl = null, result = null, nowMs = Date.now()) => {
    const label = trustLabelFor(sourceUrl, scope, capturedPageUrl, result, nowMs);
    if (label.startsWith("Tested on")) return `Human Mode tested this exact page on ${TESTED_PUBLIC_PAGE.testedOnDisplay}. Not approved by this website.`;
    if (label.startsWith("Untested page")) return "Not tested by Human Mode. Check this draft against the website.";
    return "Made-up example. It is not a public website test.";
  };

  const clearResult = async () => {
    if (state.highlightedSourceButton && state.tabId) {
      try { await sendToTab({ type: "HM_CLEAR_HIGHLIGHT" }); } catch { /* The old page may no longer exist. */ }
    }
    state.result = null;
    state.scope = null;
    state.tabId = null;
    state.highlightedSourceButton = null;
    elements.steps.replaceChildren();
    elements.warnings.replaceChildren();
    elements.warningBox.hidden = true;
    elements.result.hidden = true;
    elements.empty.hidden = false;
  };

  const recordRenderReceipt = async (result) => {
    if (!globalThis.chrome?.storage?.session || !Number.isInteger(state.tabId)) return;
    try {
      const activeAnimations = elements.result?.getAnimations?.() || [];
      await Promise.allSettled(activeAnimations.map((animation) => animation.finished));
      const expectedStepCount = Array.isArray(result?.steps) ? result.steps.length : 0;
      const renderedCards = [...(elements.steps?.querySelectorAll(".step-card") || [])];
      const renderedStepCount = renderedCards.length;
      const allCardsVisible = renderedCards.every((card) => {
        const style = getComputedStyle(card);
        const bounds = card.getBoundingClientRect();
        return style.display !== "none"
          && style.visibility !== "hidden"
          && style.opacity !== "0"
          && bounds.width > 0
          && bounds.height > 0;
      });
      const resultStyle = elements.result ? getComputedStyle(elements.result) : null;
      const resultBounds = elements.result?.getBoundingClientRect();
      const visibleResult = !elements.result?.hidden
        && resultStyle?.display !== "none"
        && resultStyle?.visibility !== "hidden"
        && resultStyle?.opacity !== "0"
        && Number(resultBounds?.width) > 0
        && Number(resultBounds?.height) > 0;
      if (!visibleResult || !allCardsVisible || renderedStepCount === 0 || renderedStepCount !== expectedStepCount) return;
      const key = "humanModeRenderReceipt";
      const stored = await chrome.storage.session.get(key);
      const previousCount = stored[key]?.renderCount;
      await chrome.storage.session.set({
        [key]: {
          tabId: state.tabId,
          mode: result?.mode,
          stepCount: renderedStepCount,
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

  const renderSteps = (result) => {
    elements.steps.replaceChildren();
    result.steps.forEach((step) => {
      const card = make("article", "step-card");
      const meta = make("div", "step-meta");
      meta.append(make("span", "kind-tag", kindLabel(step.metadata?.source_kind)));
      meta.append(make("span", step.required ? "required-tag" : "optional-tag", step.required ? "Required" : "Optional"));
      if (["medium", "high", "blocked"].includes(step.risk)) meta.append(make("span", "risk-tag", importanceLabel(step.risk)));
      card.append(meta, make("h3", "", step.title), make("p", "", step.prompt));
      if (Array.isArray(step.choices) && step.choices.length) {
        const choices = make("ul", "choice-list");
        step.choices.forEach((choice) => {
          const required = choice?.metadata?.required === true ? " — required" : "";
          const choiceLabel = `${choice?.label || "Choice"}${required}`;
          const item = make("li", "choice-item");
          item.append(make("span", "choice-label", choiceLabel));
          const choiceSelector = choice?.metadata?.source_selector;
          if (typeof choiceSelector === "string" && choiceSelector) {
            const showChoice = make("button", "choice-source-button", "Show on page");
            showChoice.type = "button";
            showChoice.dataset.defaultLabel = "Show on page";
            showChoice.dataset.defaultAriaLabel = `Show ${choice?.label || "choice"} on original page`;
            showChoice.setAttribute("aria-label", showChoice.dataset.defaultAriaLabel);
            showChoice.addEventListener("click", async () => {
              try {
                if (state.highlightedSourceButton === showChoice) {
                  const cleared = await sendToTab({ type: "HM_CLEAR_HIGHLIGHT" });
                  if (cleared?.ok) {
                    resetHighlightedSourceButton();
                    setStatus("The highlight was removed from the original page.");
                    return;
                  }
                }
                const response = await sendToTab({ type: "HM_HIGHLIGHT", selector: choiceSelector });
                if (response?.ok) {
                  resetHighlightedSourceButton();
                  text(showChoice, "Remove highlight");
                  showChoice.setAttribute("aria-label", `Remove the highlight from ${choice?.label || "this choice"}`);
                  state.highlightedSourceButton = showChoice;
                  setStatus("The matching choice is highlighted on the original page.");
                } else setStatus(response?.reason || "The matching choice could not be highlighted.");
              } catch { setStatus("The matching choice could not be highlighted.", "error"); }
            });
            item.append(showChoice);
          }
          choices.append(item);
        });
        card.append(choices);
      }
      if (step.consequence) card.append(make("p", "consequence", step.consequence));
      const source = make("button", "source-button", "Show on original page ↗");
      source.type = "button";
      source.dataset.defaultLabel = "Show on original page ↗";
      source.addEventListener("click", async () => {
        try {
          if (state.highlightedSourceButton === source) {
            const cleared = await sendToTab({ type: "HM_CLEAR_HIGHLIGHT" });
            if (cleared?.ok) {
              resetHighlightedSourceButton();
              setStatus("The highlight was removed from the original page.");
              return;
            }
          }
          const response = await sendToTab({ type: "HM_HIGHLIGHT", selector: step.metadata?.source_selector });
          if (response?.ok) {
            resetHighlightedSourceButton();
            text(source, "Remove highlight");
            state.highlightedSourceButton = source;
            setStatus("The matching item is highlighted on the original page.");
          } else setStatus(response?.reason || "The matching item could not be highlighted.");
        } catch { setStatus("The matching item could not be highlighted.", "error"); }
      });
      card.append(source);
      elements.steps.append(card);
    });
  };

  const renderResult = (result, scope = null, capturedPageUrl = null, nowMs = Date.now()) => {
    state.result = result;
    state.scope = scope;
    elements.empty.hidden = true;
    elements.result.hidden = false;
    text(elements.sourceHost, hostFrom(capturedPageUrl || result.source_url));
    text(elements.resultGoal, result.goal);
    text(elements.resultSummary, `${result.steps.length} steps from this page · ${result.extraction.required_controls} required · ${result.extraction.optional_controls} optional`);
    text(elements.trustNote, trustNoteFor(result.source_url, scope, capturedPageUrl, result, nowMs));
    if (isCountOnlyScope(scope)) {
      text(elements.scopeSummary, `One part of this page was checked · ${itemCount(scope.controls_checked)} ${scope.controls_checked === 1 ? "was" : "were"} included · ${itemCount(scope.controls_left_out, true)} ${scope.controls_left_out === 1 ? "was" : "were"} left out`);
    } else {
      text(elements.scopeSummary, "Sample view · no live page was checked");
    }
    const passed = result.verification.checks.filter((check) => check.passed).length;
    const total = result.verification.checks.length;
    text(elements.verified, result.verification.passed ? trustLabelFor(result.source_url, scope, capturedPageUrl, result, nowMs) : "Check needed");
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

  const captureCurrentPage = async () => {
    const tab = await activeTab();
    state.tabId = tab.id;
    const alreadyGranted = await chrome.permissions.contains({ origins: [tab.originPattern] });
    if (!alreadyGranted) {
      const granted = await chrome.permissions.request({ origins: [tab.originPattern] });
      if (!granted) throw new UserMessage("Page access was not allowed. Human Mode read nothing.");
    }
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    const response = await chrome.tabs.sendMessage(tab.id, { type: "HM_CAPTURE_PAGE" });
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
      })[response?.code] || "Human Mode could not read this page safely. Nothing was sent.";
      throw new UserMessage(message);
    }
    if (!isCountOnlyScope(response.scope)) {
      throw new UserMessage("Human Mode stopped because the page check was incomplete. Nothing was sent.");
    }
    return { snapshot: response.snapshot, scope: response.scope };
  };

  const compile = async () => {
    elements.compile.disabled = true;
    try {
      if (!await checkBackend()) {
        setStatus("Start the local Human Mode app before making this view. Nothing was read.", "error");
        return;
      }
      await clearResult();
      setStatus("Reading visible text and labels in one part of the page…");
      const { snapshot, scope } = await captureCurrentPage();
      setStatus("Checking each item against the page…");
      const response = await fetch(`${state.backend.replace(/\/$/, "")}/api/live/compile`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ page: snapshot, mode: mode(), user_goal: elements.goal.value.trim() || null, prefer_live_ai: false }),
      });
      if (!response.ok) throw new UserMessage("Human Mode could not make this view. Try again or check the service address.");
      const result = await response.json();
      renderResult(result, scope, snapshot.url);
      await recordRenderReceipt(result);
    } catch (error) {
      setStatus(error instanceof UserMessage ? error.message : "Human Mode could not make this view. Try again or check the service address.", "error");
    } finally { elements.compile.disabled = false; }
  };

  const loadBackend = async () => {
    try {
      if (globalThis.chrome?.storage?.local) {
        const stored = await chrome.storage.local.get("humanModeBackend");
        state.backend = stored.humanModeBackend || state.backend;
      } else state.backend = localStorage.getItem("humanModeBackend") || state.backend;
    } catch { /* Keep deterministic localhost default. */ }
    elements.backend.value = state.backend;
  };

  const saveBackend = async () => {
    const candidate = elements.backend.value.trim().replace(/\/$/, "");
    try {
      const parsed = new URL(candidate);
      if (!["http:", "https:"].includes(parsed.protocol)) throw new Error();
      state.backend = candidate;
      if (globalThis.chrome?.storage?.local) await chrome.storage.local.set({ humanModeBackend: candidate });
      else localStorage.setItem("humanModeBackend", candidate);
      const connected = await checkBackend();
      setStatus(connected ? "Local app address saved and connected." : "Local app address saved, but the app is not available.", connected ? "success" : "error");
    } catch { setStatus("Enter a valid http or https service address.", "error"); }
  };

  const preview = async () => {
    if (!new URLSearchParams(location.search).has("preview")) return;
    try {
      setStatus("Loading the sample page view…");
      const snapshot = await fetch("/api/live/sample").then((response) => response.json());
      const result = await fetch("/api/live/compile", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ page: snapshot, mode: "clearstep", user_goal: "Apply for a reduced-fee recreation pass", prefer_live_ai: false }),
      }).then((response) => response.json());
      renderResult(result);
    } catch { setStatus("The sample view could not be loaded.", "error"); }
  };

  elements.compile?.addEventListener("click", compile);
  elements.saveBackend?.addEventListener("click", saveBackend);
  document.querySelectorAll("input[name='mode']").forEach((input) => input.addEventListener("change", () => {
    if (state.result) setStatus("View changed. Choose Make my view again to update this page.");
  }));

  window.HumanModePanel = Object.freeze({ renderResult, setStatus, clearResult, checkBackend, isCountOnlyScope, trustLabelFor, trustNoteFor, matchesTestedPageFingerprint });
  loadBackend().then(async () => { await checkBackend(); await preview(); });
})();
