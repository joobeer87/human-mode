(() => {
  const CONTENT_PROTOCOL = "human-mode-content/1";
  const ADAPTER_VERSION = "human-mode-live-adapter/0.4";
  const SNAPSHOT_VERSION = "human-mode-live-page/0.4";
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
  let capturedSourceNodes = new Map();

  const clean = (value, max = 1000) => String(value || "").replace(/\s+/g, " ").trim().slice(0, max);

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
    if (hasOpenShadowTaskControls(selected.region)) return { ok: false, code: "unsupported_shadow_controls" };
    if (selected.controls.length > MAX.elements) return { ok: false, code: "task_region_too_large" };
    if (hasAmbiguousLabelReference(selected.region) || selected.controls.some(hasAmbiguousLabelReference)) {
      return { ok: false, code: "ambiguous_label_reference" };
    }
    const unnamedEnabled = selected.controls.filter((control) => !isDisabled(control) && !explicitNameFor(control));
    if (unnamedEnabled.length) return { ok: false, code: "unnamed_task_controls" };
    if (hasDuplicateEnabledActionLabels(selected.controls)) return { ok: false, code: "ambiguous_task_buttons" };
    const missingSourceLink = selected.controls.some((control) => !selectorFor(control)) || !selectorFor(selected.region);
    if (missingSourceLink) return { ok: false, code: "source_link_too_deep" };
    return { ok: true, mainAreas, selected, candidatesConsidered: candidates.length };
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

  const buildCapture = () => {
    capturedSourceNodes = new Map();
    const selection = selectTaskRegion();
    if (!selection.ok) return selection;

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

    const textBlocks = [...selected.region.querySelectorAll("p, li, legend, [role='note'], [role='alert']")]
      .filter(visible).slice(0, MAX.textBlocks).map((node) => {
        const selector = selectorFor(node);
        if (!selector) return null;
        return {
          kind: node.matches("li") ? "list-item" : node.matches("legend") ? "legend" : node.matches("[role='note'],[role='alert']") ? "notice" : "paragraph",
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
    return { ok: true, snapshot, scope };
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
    if (message?.type === "HM_STATUS_V1") {
      sendResponse({
        ok: true,
        protocol: CONTENT_PROTOCOL,
        adapter: ADAPTER_VERSION,
        snapshot: SNAPSHOT_VERSION,
      });
      return false;
    }
    if (message?.type === "HM_CAPTURE_PAGE_V1") {
      try { sendResponse(buildCapture()); }
      catch { sendResponse({ ok: false, code: "page_read_failed" }); }
      return true;
    }
    if (message?.type === "HM_HIGHLIGHT_V1") {
      sendResponse(highlight(message.selector));
      return false;
    }
    if (message?.type === "HM_CLEAR_HIGHLIGHT_V1") {
      sendResponse(clearHighlight());
      return false;
    }
    return false;
  });

  // Inspectable, side-effect-free functions for deterministic browser-harness validation.
  window.__HumanModeLiveTest = Object.freeze({ capturePage, captureTaskRegion: buildCapture, sanitizeUrl, highlight, clearHighlight });
})();
