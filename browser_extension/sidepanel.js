(() => {
  const $ = (selector) => document.querySelector(selector);
  const state = { result: null, tabId: null, backend: "http://127.0.0.1:8000" };
  const elements = {
    compile: $("#compileButton"), status: $("#statusText"), empty: $("#emptyStage"), result: $("#resultPanel"),
    goal: $("#goalInput"), backend: $("#backendInput"), saveBackend: $("#saveBackendButton"),
    sourceHost: $("#sourceHost"), resultGoal: $("#resultGoal"), resultSummary: $("#resultSummary"),
    verified: $("#verifiedPill"), proof: $("#proofStrip"), steps: $("#stepList"),
    warningBox: $("#warningBox"), warnings: $("#warningList"),
  };

  const text = (node, value) => { if (node) node.textContent = value; };
  const mode = () => document.querySelector("input[name='mode']:checked")?.value || "clearstep";
  const setStatus = (message, tone = "neutral") => {
    text(elements.status, message);
    if (elements.status) elements.status.dataset.tone = tone;
  };
  const hostFrom = (url) => { try { return new URL(url).host; } catch { return "Source website"; } };

  const make = (tag, className, content) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  };

  const sendToTab = async (message) => {
    if (!globalThis.chrome?.tabs || !state.tabId) throw new Error("No active website tab is available.");
    return chrome.tabs.sendMessage(state.tabId, message);
  };

  const renderSteps = (result) => {
    elements.steps.replaceChildren();
    result.steps.forEach((step) => {
      const card = make("article", "step-card");
      const meta = make("div", "step-meta");
      meta.append(make("span", "kind-tag", String(step.metadata?.source_kind || "source").replace("_", " ")));
      meta.append(make("span", step.required ? "required-tag" : "optional-tag", step.required ? "Required" : "Optional"));
      if (["medium", "high", "blocked"].includes(step.risk)) meta.append(make("span", "risk-tag", `${step.risk} consequence`));
      card.append(meta, make("h3", "", step.title), make("p", "", step.prompt));
      if (step.consequence) card.append(make("p", "consequence", step.consequence));
      const source = make("button", "source-button", "Show on original page ↗");
      source.type = "button";
      source.addEventListener("click", async () => {
        try {
          const response = await sendToTab({ type: "HM_HIGHLIGHT", selector: step.metadata?.source_selector });
          setStatus(response?.ok ? "Source evidence highlighted on the original page." : response?.reason || "Source element could not be highlighted.");
        } catch (error) { setStatus(`Highlight unavailable: ${error.message}`, "error"); }
      });
      card.append(source);
      elements.steps.append(card);
    });
  };

  const renderResult = (result) => {
    state.result = result;
    elements.empty.hidden = true;
    elements.result.hidden = false;
    text(elements.sourceHost, hostFrom(result.source_url));
    text(elements.resultGoal, result.goal);
    text(elements.resultSummary, `${result.steps.length} source-linked steps · ${result.extraction.required_controls} required · ${result.extraction.optional_controls} optional`);
    const passed = result.verification.checks.filter((check) => check.passed).length;
    const total = result.verification.checks.length;
    text(elements.verified, result.verification.passed ? "Semantics verified" : "Review required");
    elements.verified.classList.toggle("failed", !result.verification.passed);
    elements.proof.replaceChildren(
      make("span", "", `${passed}/${total} semantic checks`),
      make("span", "", "No field values"),
      make("span", "", "No clicks or actions"),
      make("span", "", `${result.extraction.source_links} evidence links`),
    );
    renderSteps(result);
    elements.warnings.replaceChildren();
    (result.warnings || []).forEach((warning) => elements.warnings.append(make("li", "", warning)));
    elements.warningBox.hidden = !(result.warnings || []).length;
    setStatus("Compiled successfully. The original website remains unchanged.", "success");
  };

  const activeTab = async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id || !tab.url) throw new Error("Open a normal http or https website first.");
    const parsed = new URL(tab.url);
    if (!["http:", "https:"].includes(parsed.protocol)) throw new Error("Human Mode can only inspect http or https pages.");
    return { ...tab, originPattern: `${parsed.origin}/*` };
  };

  const captureCurrentPage = async () => {
    const tab = await activeTab();
    state.tabId = tab.id;
    const alreadyGranted = await chrome.permissions.contains({ origins: [tab.originPattern] });
    if (!alreadyGranted) {
      const granted = await chrome.permissions.request({ origins: [tab.originPattern] });
      if (!granted) throw new Error("Page access was not granted. Human Mode read nothing.");
    }
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    const response = await chrome.tabs.sendMessage(tab.id, { type: "HM_CAPTURE_PAGE" });
    if (!response?.ok || !response.snapshot) throw new Error(response?.error || "The page snapshot could not be created.");
    return response.snapshot;
  };

  const compile = async () => {
    elements.compile.disabled = true;
    setStatus("Mapping visible structure and labels…");
    try {
      const snapshot = await captureCurrentPage();
      setStatus("Linking source evidence and locking action authority…");
      const response = await fetch(`${state.backend.replace(/\/$/, "")}/api/live/compile`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ page: snapshot, mode: mode(), user_goal: elements.goal.value.trim() || null, prefer_live_ai: false }),
      });
      if (!response.ok) throw new Error(`Compiler returned ${response.status}: ${await response.text()}`);
      renderResult(await response.json());
    } catch (error) {
      setStatus(error.message || String(error), "error");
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
      setStatus("Local compiler URL saved.", "success");
    } catch { setStatus("Enter a valid http or https compiler URL.", "error"); }
  };

  const preview = async () => {
    if (!new URLSearchParams(location.search).has("preview")) return;
    try {
      setStatus("Loading the deterministic live-adapter preview…");
      const snapshot = await fetch("/api/live/sample").then((response) => response.json());
      const result = await fetch("/api/live/compile", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ page: snapshot, mode: "clearstep", user_goal: "Apply for a reduced-fee recreation pass", prefer_live_ai: false }),
      }).then((response) => response.json());
      renderResult(result);
    } catch (error) { setStatus(`Preview unavailable: ${error.message}`, "error"); }
  };

  elements.compile?.addEventListener("click", compile);
  elements.saveBackend?.addEventListener("click", saveBackend);
  document.querySelectorAll("input[name='mode']").forEach((input) => input.addEventListener("change", () => {
    if (state.result) setStatus("Mode changed. Compile again to render the same source task differently.");
  }));

  window.HumanModePanel = Object.freeze({ renderResult, setStatus });
  loadBackend().then(preview);
})();
