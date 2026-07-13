(() => {
  if (window.__HUMAN_MODE_LIVE_ADAPTER__) return;
  window.__HUMAN_MODE_LIVE_ADAPTER__ = true;

  const MAX = { headings: 40, textBlocks: 100, elements: 160, forms: 20 };

  const clean = (value, max = 1000) => String(value || "").replace(/\s+/g, " ").trim().slice(0, max);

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

  const visible = (element) => {
    const style = getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    return style.display !== "none" && style.visibility !== "hidden" && !element.hidden && rect.width >= 0 && rect.height >= 0;
  };

  const selectorFor = (element) => {
    if (element.id) return `#${CSS.escape(element.id)}`;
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
      current = parent;
      if (parts.length >= 7) break;
    }
    return `body > ${parts.join(" > ")}`;
  };

  const textFromIds = (ids) => clean(
    ids.split(/\s+/).map((id) => document.getElementById(id)?.textContent || "").join(" "),
    400,
  );

  const labelFor = (element) => {
    const ariaLabel = clean(element.getAttribute("aria-label"), 400);
    if (ariaLabel) return ariaLabel;
    const labelledBy = element.getAttribute("aria-labelledby");
    if (labelledBy) {
      const labelled = textFromIds(labelledBy);
      if (labelled) return labelled;
    }
    if (element.labels?.length) {
      const labels = [...element.labels].map((label) => clean(label.textContent, 240)).filter(Boolean);
      if (labels.length) return labels.join(" / ").slice(0, 400);
    }
    const wrappingLabel = element.closest("label");
    if (wrappingLabel) {
      const wrapped = clean(wrappingLabel.textContent, 400);
      if (wrapped) return wrapped;
    }
    const placeholder = clean(element.getAttribute("placeholder"), 400);
    if (placeholder) return placeholder;
    const title = clean(element.getAttribute("title"), 400);
    if (title) return title;
    const text = clean(element.textContent, 400);
    if (text) return text;
    const name = clean(element.getAttribute("name"), 200);
    return name || `${element.localName} control`;
  };

  const optionsFor = (element) => {
    if (element instanceof HTMLSelectElement) {
      return [...element.options].map((option) => clean(option.textContent, 240)).filter(Boolean).slice(0, 80);
    }
    if (element instanceof HTMLInputElement && ["radio", "checkbox"].includes(element.type)) {
      return [labelFor(element)];
    }
    return [];
  };

  const capturePage = () => {
    let hiddenControls = 0;
    let passwordControls = 0;
    const controls = [...document.querySelectorAll("input, select, textarea, button, a[href]")];
    const elements = [];

    controls.slice(0, 500).forEach((element, index) => {
      if (element instanceof HTMLInputElement && element.type === "hidden") {
        hiddenControls += 1;
        return;
      }
      if (!visible(element)) return;
      const inputType = element instanceof HTMLInputElement ? element.type : null;
      if (inputType === "password") passwordControls += 1;
      const tag = element.localName;
      if (!["input", "select", "textarea", "button", "a"].includes(tag)) return;
      const label = labelFor(element);
      const valueState = inputType === "password"
        ? "sensitive-omitted"
        : ["input", "select", "textarea"].includes(tag)
          ? "not-inspected"
          : "not-applicable";
      elements.push({
        element_id: clean(element.id || element.getAttribute("name") || `element-${index + 1}`, 120),
        tag,
        role: clean(element.getAttribute("role"), 80) || null,
        input_type: inputType || (tag === "button" ? clean(element.getAttribute("type") || "button", 40) : null),
        label,
        accessible_name: label,
        selector: selectorFor(element),
        required: Boolean(element.required || element.getAttribute("aria-required") === "true"),
        disabled: Boolean(element.disabled || element.getAttribute("aria-disabled") === "true"),
        options: optionsFor(element),
        value_state: valueState,
        autocomplete: clean(element.getAttribute("autocomplete"), 120) || null,
      });
    });

    const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")]
      .filter(visible)
      .slice(0, MAX.headings)
      .map((heading) => ({
        level: Number(heading.localName.slice(1)),
        text: clean(heading.textContent, 280),
        selector: selectorFor(heading),
      }))
      .filter((heading) => heading.text);

    const textBlocks = [...document.querySelectorAll("p, li, legend, [role='note'], [role='alert']")]
      .filter(visible)
      .slice(0, MAX.textBlocks)
      .map((node) => ({
        kind: node.matches("li") ? "list-item" : node.matches("legend") ? "legend" : node.matches("[role='note'],[role='alert']") ? "notice" : "paragraph",
        text: clean(node.textContent, 1000),
        selector: selectorFor(node),
      }))
      .filter((block) => block.text);

    const forms = [...document.forms].slice(0, MAX.forms).map((form) => ({
      selector: selectorFor(form),
      method: ["get", "post", "dialog"].includes(form.method?.toLowerCase()) ? form.method.toLowerCase() : "unknown",
      action_url: sanitizeUrl(form.action || location.href),
      control_count: form.elements.length,
    }));

    const manifestLink = document.querySelector("link[rel='human-mode']");
    const publicUrl = sanitizeUrl(location.href);
    const parsed = publicUrl ? new URL(publicUrl) : null;
    return {
      schema_version: "human-mode-live-page/0.4",
      page_id: `live-${(crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`).replaceAll("-", "").replace(".", "").slice(0, 12)}`,
      url: publicUrl,
      origin: parsed?.origin || null,
      title: clean(document.title || headings[0]?.text || "Untitled page", 500),
      language: clean(document.documentElement.lang || "und", 40),
      captured_at: new Date().toISOString(),
      headings,
      text_blocks: textBlocks,
      elements: elements.slice(0, MAX.elements),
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
  };

  const HIGHLIGHT_CLASS = "human-mode-live-highlight";
  const HIGHLIGHT_STYLE_ID = "human-mode-live-highlight-style";
  const HIGHLIGHT_CSS = `
    .${HIGHLIGHT_CLASS} {
      outline: 5px solid #ffbd2e !important;
      outline-offset: 5px !important;
      box-shadow: 0 0 0 10px rgba(255, 189, 46, .23) !important;
      border-radius: 10px !important;
    }
  `;

  const clearHighlight = () => {
    document.querySelectorAll(`.${HIGHLIGHT_CLASS}`).forEach((node) => node.classList.remove(HIGHLIGHT_CLASS));
    document.getElementById(HIGHLIGHT_STYLE_ID)?.remove();
    return { ok: true };
  };

  const highlight = (selector) => {
    clearHighlight();
    let target;
    try { target = document.querySelector(selector); } catch { return { ok: false, reason: "Invalid source selector" }; }
    if (!target) return { ok: false, reason: "Source element is no longer present" };
    const style = document.createElement("style");
    style.id = HIGHLIGHT_STYLE_ID;
    style.textContent = HIGHLIGHT_CSS;
    document.documentElement.append(style);
    target.classList.add(HIGHLIGHT_CLASS);
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    return { ok: true, selector };
  };

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message?.type === "HM_CAPTURE_PAGE") {
      try { sendResponse({ ok: true, snapshot: capturePage() }); }
      catch (error) { sendResponse({ ok: false, error: String(error) }); }
      return true;
    }
    if (message?.type === "HM_HIGHLIGHT") {
      sendResponse(highlight(message.selector));
      return false;
    }
    if (message?.type === "HM_CLEAR_HIGHLIGHT") {
      sendResponse(clearHighlight());
      return false;
    }
    return false;
  });

  // Inspectable, side-effect-free functions for deterministic browser-harness validation.
  window.__HumanModeLiveTest = Object.freeze({ capturePage, sanitizeUrl, highlight, clearHighlight });
})();
