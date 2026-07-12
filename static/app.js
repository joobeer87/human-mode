"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const scenarioConfig = {
  transit: { url: "demo.local/transit/renew", frame: "/demo/transit", recommended: "clearstep" },
  toy: { url: "demo.local/toyorbit/space-toys", frame: "/demo/toy", recommended: "picturepath" },
};
const modeLabels = { clearstep: "ClearStep", picturepath: "PicturePath", focus: "Focus", trust: "Trust" };

const state = {
  scenario: "transit",
  mode: "clearstep",
  view: "journey",
  experience: null,
  currentStep: 0,
  values: {},
  supporterShares: [],
  receipt: null,
  selectedGraphNode: null,
  pendingAction: null,
  capabilities: null,
  pendingSupportNode: null,
  demo: {
    active: false, paused: false, index: 0, timer: null,
    speed: Math.max(0.05, Number(new URLSearchParams(window.location.search).get("demoSpeed") || 1)),
  },
  passport: {
    language: "en-CA", instruction_density: "low", steps_visible: 1,
    audio_support: true, symbol_support: "optional", confirmation_level: "explicit",
    reduced_motion: false,
    support_permissions: {
      default: "none", allow_single_question_share: true, allow_single_field_share: true,
      allow_document_excerpt_share: false, allowed_contacts: ["Dad", "Trusted supporter"],
    },
  },
};

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try { const body = await response.json(); detail = body.detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return response.json();
}

function escapeHtml(value) {
  return String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#039;");
}
function money(value) { return new Intl.NumberFormat(state.passport.language, { style: "currency", currency: "CAD" }).format(Number(value || 0)); }
function sleep(ms) { return new Promise(resolve => window.setTimeout(resolve, ms)); }
function toast(message) { const item = document.createElement("div"); item.className = "toast"; item.textContent = message; $("#toastRegion").append(item); setTimeout(() => item.remove(), 3600); }
function postToSite(message) { $("#siteFrame")?.contentWindow?.postMessage(message, window.location.origin); }
function syncValueToSite(field, value) { postToSite({ type: "human-mode-field", field, value }); }
function speak(text) {
  if (!state.passport.audio_support || !window.speechSynthesis) { toast("Audio support is disabled or unavailable."); return; }
  window.speechSynthesis.cancel(); const utterance = new SpeechSynthesisUtterance(text); utterance.lang = state.passport.language; utterance.rate = .9; window.speechSynthesis.speak(utterance);
}
function pulseEvidencePanels() {
  const source = $(".site-panel"), adapted = $(".adaptive-panel");
  [source, adapted].forEach(node => {
    if (!node) return;
    node.classList.remove("is-evidence-target");
    void node.offsetWidth;
    node.classList.add("is-evidence-target");
    window.setTimeout(() => node.classList.remove("is-evidence-target"), 850);
  });
}
function showSource(ref) {
  if (!ref) return;
  pulseEvidencePanels();
  if (ref.source_type === "page" && !ref.locator.startsWith("/")) {
    postToSite({ type: "human-mode-highlight", locator: ref.locator });
    toast(`Highlighted source: ${ref.label}`);
  } else if (ref.locator?.startsWith("/")) {
    window.open(ref.locator, "_blank", "noopener,noreferrer");
  }
}

function updateActiveButtons() {
  $$(".scenario-button").forEach(b => b.classList.toggle("is-active", b.dataset.scenario === state.scenario));
  $$(".mode-button").forEach(b => b.classList.toggle("is-active", b.dataset.mode === state.mode));
  $$(".nav-button").forEach(b => b.classList.toggle("is-active", b.dataset.view === state.view));
  document.body.dataset.mode = state.mode;
  document.body.dataset.scenario = state.scenario;
}
function setView(view) {
  state.view = view; updateActiveButtons(); window.scrollTo({ top: 0, behavior: "auto" });
  $$('[data-view-panel]').forEach(panel => { const active = panel.dataset.viewPanel === view; panel.hidden = !active; panel.classList.toggle("is-active", active); });
  if (view === "graph") renderGraph();
  if (view === "studio") renderStudio();
}
function renderEmptyState() {
  const label = modeLabels[state.mode] || "Human Mode";
  const journey = state.scenario === "toy" ? "a supervised toy request" : "a transit-card renewal";
  $("#adaptiveContent").innerHTML = `<div class="empty-state">
    <div class="empty-kicker">${escapeHtml(label)} is ready</div>
    <h2>This page can meet you where you are.</h2>
    <p>Human Mode will map ${escapeHtml(journey)}, preserve the website’s meaning, and rebuild only the path you need.</p>
    <div class="empty-modes" aria-label="What Human Mode will do">
      <div class="empty-mode"><span>01</span><strong>Understand the goal</strong><small>Not just the words on screen.</small></div>
      <div class="empty-mode"><span>02</span><strong>Rebuild the path</strong><small>For the interaction mode you chose.</small></div>
      <div class="empty-mode"><span>03</span><strong>Stop before consequences</strong><small>You approve what is sent.</small></div>
    </div>
    <div class="empty-actions"><button class="primary-button" type="button" id="emptyActivateButton">Adapt this page</button><span class="empty-note"><span aria-hidden="true">✓</span> No diagnosis. No hidden action.</span></div>
  </div>`;
  $("#emptyActivateButton")?.addEventListener("click", compileExperience);
}
function resetJourney() {
  state.experience = null; state.currentStep = 0; state.values = {}; state.supporterShares = []; state.receipt = null; state.pendingAction = null;
  document.body.classList.remove("is-compiled", "is-compiling", "just-compiled", "is-mode-switching");
  $("#verificationBadge").hidden = true;
  $("#evidenceRibbon").hidden = true;
  postToSite({ type: "human-mode-clear-highlight" });
  renderEmptyState();
}
function setScenario(scenario) {
  if (!scenarioConfig[scenario]) return;
  state.scenario = scenario; state.mode = scenarioConfig[scenario].recommended; state.selectedGraphNode = null;
  $("#browserUrl").textContent = scenarioConfig[scenario].url; $("#siteFrame").src = scenarioConfig[scenario].frame;
  resetJourney(); updateActiveButtons(); window.scrollTo({ top: 0, behavior: "auto" });
  if (state.view === "studio") renderStudio();
  if (state.view === "graph") renderGraph();
}

function renderCompileStage() {
  const label = modeLabels[state.mode] || "Human Mode";
  $("#adaptiveContent").innerHTML = `<div class="compile-theatre" data-testid="compile-theatre">
    <div class="compile-stage-inner">
      <div class="compile-orbit" aria-hidden="true"><span class="compile-particle"></span><span class="compile-particle p2"></span><span class="compile-core">H</span></div>
      <div class="eyebrow">MEAT runtime · ${escapeHtml(label)}</div>
      <h2>Rebuilding the path, not the task.</h2>
      <p>Meaning, evidence, actions, and trust are checked before a new interface appears.</p>
      <div class="compile-steps" aria-label="Compilation stages">
        <div class="compile-step"><span>1</span><strong>Map the goal and required decisions</strong><em>reading</em></div>
        <div class="compile-step"><span>2</span><strong>Connect every step to source evidence</strong><em>linked</em></div>
        <div class="compile-step"><span>3</span><strong>Preserve optional fields and consequences</strong><em>locked</em></div>
        <div class="compile-step"><span>4</span><strong>Render for ${escapeHtml(label)}</strong><em>ready</em></div>
      </div>
    </div>
  </div>`;
}

async function compileExperience(options = {}) {
  if (!options || options instanceof Event || typeof options !== "object") options = {};
  const button = $("#activateButton");
  const original = button?.innerHTML || "Adapt this page";
  const previousValues = { ...state.values };
  const previousStep = state.currentStep;
  if (button) { button.disabled = true; button.innerHTML = "Mapping the task…"; }
  document.body.classList.add("is-compiling");
  document.body.classList.remove("just-compiled");
  $("#verificationBadge").hidden = true;
  $("#evidenceRibbon").hidden = true;
  postToSite({ type: "human-mode-scan", active: true, mode: state.mode });
  renderCompileStage();
  try {
    const request = api("/api/compile", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, passport: state.passport, prefer_live_ai: $("#liveAiToggle").checked }) });
    const minimum = state.passport.reduced_motion ? 60 : (options.demo ? 420 : 720);
    const [experience] = await Promise.all([request, sleep(minimum)]);
    state.experience = experience;
    state.currentStep = options.preservePosition ? Math.min(previousStep, experience.steps.length - 1) : 0;
    if (options.preserveValues) state.values = previousValues;
    else state.values = state.scenario === "transit" ? { eligibility_start_date: "2026-06-01", eligibility_document: "transit_eligibility_letter.pdf" } : {};
    state.supporterShares = options.preserveValues ? state.supporterShares : [];
    $("#verificationBadge").hidden = !experience.verification.passed;
    document.body.classList.remove("is-compiling");
    document.body.classList.add("is-compiled", "just-compiled");
    renderExperience();
    renderGraph();
    postToSite({ type: "human-mode-scan", active: false });
    postToSite({ type: "human-mode-active", mode: state.mode });
    if (!options.quiet) toast(`${modeLabels[state.mode]} is ready. Meaning preserved.`);
    window.setTimeout(() => document.body.classList.remove("just-compiled"), 1200);
    return experience;
  } catch (error) {
    document.body.classList.remove("is-compiling");
    postToSite({ type: "human-mode-scan", active: false });
    renderEmptyState();
    toast(`Compilation failed: ${error.message}`);
    throw error;
  } finally {
    if (button) { button.disabled = false; button.innerHTML = original; }
  }
}

function currentStep() { return state.experience?.steps[state.currentStep] || null; }
function stepField(step) { return step.metadata?.field || null; }
function selectedProduct() {
  const id = state.values.selected_product;
  for (const step of state.experience?.steps || []) { const product = step.choices?.find(c => c.id === id); if (product) return product; }
  return null;
}
function choiceMarkup(step) {
  const field = stepField(step), current = state.values[field];
  return `<div class="choice-grid" role="radiogroup" aria-label="${escapeHtml(step.title)}">${step.choices.map(choice => `<button type="button" class="choice-card ${current === choice.id ? "is-selected" : ""}" data-choice-id="${escapeHtml(choice.id)}" role="radio" aria-checked="${current === choice.id}"><span class="choice-icon">${escapeHtml(choice.icon || "•")}</span><span><strong>${escapeHtml(choice.label)}</strong>${choice.metadata?.description ? `<small>${escapeHtml(choice.metadata.description)}</small>` : ""}</span></button>`).join("")}</div>`;
}
function productMarkup(step) {
  const current = state.values.selected_product;
  return `<div class="product-grid" role="radiogroup" aria-label="Choose a product">${step.choices.map(product => { const m = product.metadata || {}; return `<button type="button" class="product-card ${current === product.id ? "is-selected" : ""}" data-product-id="${escapeHtml(product.id)}" role="radio" aria-checked="${current === product.id}"><img src="${escapeHtml(product.image)}" alt=""><strong>${escapeHtml(product.label)}</strong><span class="product-price">${money(m.price)}</span><div class="product-meta">${m.sponsored ? `<span class="meta-pill sponsored">Sponsored</span>` : `<span class="meta-pill">Not sponsored</span>`}<span class="meta-pill">${escapeHtml(m.age || "")}</span></div></button>`; }).join("")}</div>`;
}
function productSummaryMarkup() {
  const product = selectedProduct(); if (!product) return `<div class="help-box">Choose a product first.</div>`;
  const m = product.metadata || {}; return `<div class="selected-product-summary"><img src="${escapeHtml(product.image)}" alt=""><div><h4>${escapeHtml(product.label)}</h4><p>${escapeHtml(m.description || "")}</p><p><strong>${money(m.price)}</strong> · ${escapeHtml(m.seller || "")}</p><p>${escapeHtml(m.shipping || "")}</p><button type="button" class="small-button" id="speakProductButton">🔊 Hear this choice</button></div></div>`;
}
function trustMarkup(step) {
  if (state.scenario === "toy") {
    const product = selectedProduct(), m = product?.metadata || {};
    return `<div class="trust-list"><div class="trust-row"><span>Parent price limit</span><strong>${money(step.metadata?.max_price || 35)}</strong></div><div class="trust-row"><span>Selected product</span><strong>${escapeHtml(product?.label || "Not selected yet")}</strong></div>${product ? `<div class="trust-row"><span>Seller</span><strong>${escapeHtml(m.seller)}</strong></div><div class="trust-row"><span>Sponsored placement</span><strong>${m.sponsored ? "Yes — disclosed" : "No"}</strong></div><div class="trust-row"><span>Recurring charge</span><strong>${m.recurring ? "Yes" : "No"}</strong></div>` : ""}<div class="trust-row blocked-row"><span>Child checkout authority</span><strong>Blocked</strong></div></div>`;
  }
  return `<div class="trust-list"><div class="trust-row"><span>Required</span><strong>Card number, eligibility proof, start date</strong></div><div class="trust-row"><span>Optional</span><strong>Phone number ${state.values.phone?.trim() ? "included by choice" : "omitted"}</strong></div><div class="trust-row"><span>Payment</span><strong>None</strong></div><div class="trust-row"><span>Final consequence</span><strong>Application sent to MetroLink</strong></div></div>`;
}
function reviewMarkup() {
  if (state.scenario === "toy") {
    const p = selectedProduct(), m = p?.metadata || {};
    return `<div class="review-list"><div class="review-row"><span>Choice</span><strong>${escapeHtml(p?.label || "Not selected")}</strong></div><div class="review-row"><span>Price and seller</span><strong>${p ? `${money(m.price)} · ${escapeHtml(m.seller)}` : "—"}</strong></div><div class="review-row"><span>Sponsored</span><strong>${m.sponsored ? "Yes — disclosed" : "No"}</strong></div><div class="review-row"><span>Action</span><strong>Send one request to Dad</strong></div><div class="review-row blocked-row"><span>Purchase</span><strong>Blocked</strong></div></div>`;
  }
  const basisLabels = { eligibility_letter: "Approved eligibility letter", disability_assistance: "Disability assistance", not_sure: "Not sure" };
  return `<div class="review-list"><div class="review-row"><span>Card number</span><strong>${escapeHtml(state.values.card_number || "Not entered")}</strong></div><div class="review-row"><span>Eligibility</span><strong>${escapeHtml(basisLabels[state.values.eligibility_basis] || "Not selected")}</strong></div><div class="review-row"><span>Evidence</span><strong>Eligibility letter · 2026-06-01</strong></div><div class="review-row"><span>Phone</span><strong>${escapeHtml(state.values.phone?.trim() || "Omitted — optional")}</strong></div><div class="review-row"><span>Final action</span><strong>Simulated submission to MetroLink</strong></div></div>`;
}
function documentMarkup(step) {
  return `<div class="document-card"><div class="document-thumb">PDF</div><div><h4>Eligibility letter</h4><p>Verified source: eligibility effective June 1, 2026.</p><div class="inline-actions"><button type="button" class="small-button" data-source-index="0">View source</button>${step.metadata?.allow_support && state.passport.support_permissions.allow_single_question_share ? `<button type="button" class="small-button" id="askSupportButton">Ask someone</button>` : ""}</div></div></div><div class="step-control"><label for="stepDate">Eligibility start date</label><input id="stepDate" type="date" value="${escapeHtml(state.values.eligibility_start_date || step.metadata?.date || "")}"><div class="input-hint">Taken from the source letter, not guessed.</div></div>`;
}
function stepControlMarkup(step) {
  const field = stepField(step);
  if (step.input_type === "text") return `<label for="stepInput">${step.metadata?.optional ? "Optional answer" : "Your answer"}</label><input class="text-input" id="stepInput" value="${escapeHtml(state.values[field] || "")}" ${step.required ? "required" : ""} placeholder="${field === "card_number" ? "4820017742" : "Area code and number"}"><div class="input-hint">${step.metadata?.optional ? "Leave empty to omit this information." : "Human Mode checks the format before continuing."}</div>`;
  if (step.input_type === "choice") return `${choiceMarkup(step)}${step.metadata?.document ? `<div class="help-box">The selected eligibility option will be checked against the source letter dated 2026-06-01.</div>` : ""}`;
  if (step.input_type === "document") return documentMarkup(step);
  if (step.input_type === "product_grid") return productMarkup(step);
  if (step.input_type === "summary") return productSummaryMarkup();
  if (step.input_type === "trust_review") return trustMarkup(step);
  if (step.input_type === "review") return reviewMarkup();
  return `<div class="help-box">No input needed for this step.</div>`;
}
function sourceStrip(step) {
  if (!step.source_refs?.length) return "";
  return `<div class="source-strip">${step.source_refs.map((ref, i) => `<button type="button" class="source-button" data-source-index="${i}">↗ ${escapeHtml(ref.label)}</button>`).join("")}</div>`;
}

function updateEvidenceRibbon(step) {
  const ribbon = $("#evidenceRibbon");
  if (!ribbon || !step) return;
  const ref = step.source_refs?.find(item => item.source_type === "page") || step.source_refs?.[0];
  const sourceLabel = ref?.label || "Declared task semantics";
  $("#evidenceKicker").textContent = `${ref?.source_type || "task"} evidence · step ${state.currentStep + 1}`;
  $("#evidenceLabel").textContent = `${sourceLabel} → ${step.title}`;
  $("#evidenceState").textContent = step.risk === "high" ? "Guarded" : "Mapped";
  ribbon.hidden = false;
  ribbon.classList.remove("is-updating");
  void ribbon.offsetWidth;
  ribbon.classList.add("is-updating");
}
function highlightCurrentStep(step) {
  postToSite({ type: "human-mode-clear-highlight" });
  if (step?.input_type === "product_grid" && state.values.selected_product) {
    window.setTimeout(() => postToSite({ type: "human-mode-product", product_id: state.values.selected_product }), 90);
  } else {
    const ref = step?.source_refs?.find(item => item.source_type === "page" && !item.locator.startsWith("/"));
    if (ref) window.setTimeout(() => postToSite({ type: "human-mode-highlight", locator: ref.locator, passive: true }), 90);
  }
  pulseEvidencePanels();
}

function renderExperience() {
  if (!state.experience) return renderEmptyState();
  const step = currentStep();
  const total = state.experience.steps.length;
  const pct = ((state.currentStep + 1) / total) * 100;
  const stepNumber = String(state.currentStep + 1).padStart(2, "0");
  const compilerLabel = state.experience.compiler === "fixture" ? "Verified local demo" : `${state.experience.compiler} assisted`;
  const finalLabel = step.action_id === "action.send_parent_request" ? "Ask Dad" : "Review before sending";
  $("#adaptiveContent").innerHTML = `<div class="experience-shell" data-testid="experience-shell" data-mode="${escapeHtml(state.mode)}">
    <div class="experience-top">
      <div class="experience-meta">
        <div class="experience-title"><div class="eyebrow">${escapeHtml(modeLabels[state.mode])} · ${escapeHtml(state.experience.scenario_label)}</div><h2>${escapeHtml(state.experience.goal)}</h2><p>The task meaning is locked to the original website.</p></div>
        <span class="compiler-chip">${escapeHtml(compilerLabel)}</span>
      </div>
      <div class="progress-row"><div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div><span class="progress-label">Step ${state.currentStep + 1} of ${total}</span></div>
    </div>
    <div class="step-area">
      <article class="step-card">
        <div class="step-number" aria-hidden="true">${stepNumber}</div>
        <div class="step-heading"><div class="step-icon" aria-hidden="true">${escapeHtml(step.icon)}</div><div><h3>${escapeHtml(step.title)}</h3><p>${escapeHtml(step.prompt)}</p></div>${step.audio_text ? `<button type="button" class="speak-button" id="speakStepButton" aria-label="Read this step aloud">Read aloud</button>` : ""}</div>
        ${step.help_text ? `<div class="help-box">${escapeHtml(step.help_text)}</div>` : ""}
        <div class="step-control">${stepControlMarkup(step)}</div>
        ${sourceStrip(step)}
      </article>
    </div>
    <div class="validation-strip"><span>${state.experience.verification.checks.filter(c => c.passed).length}/${state.experience.verification.checks.length} meaning checks passed</span><button type="button" id="inspectGraphButton">See why this is safe ↗</button></div>
    <footer class="step-footer"><button type="button" class="secondary-button" id="backStepButton" ${state.currentStep === 0 ? "disabled" : ""}>Back</button><button type="button" class="primary-button" data-testid="next-step" id="nextStepButton">${state.currentStep === total - 1 ? finalLabel : "Continue"}</button></footer>
  </div>`;
  $("#adaptiveContent").scrollTop = 0;
  bindStepEvents(step);
  updateEvidenceRibbon(step);
  highlightCurrentStep(step);
}
function bindStepEvents(step) {
  $("#speakStepButton")?.addEventListener("click", () => speak(step.audio_text || step.prompt));
  $("#speakProductButton")?.addEventListener("click", () => { const p = selectedProduct(); if (p) speak(`${p.label}. ${p.metadata.description}. ${money(p.metadata.price)}.`); });
  $$(".choice-card").forEach(button => button.addEventListener("click", () => { state.values[stepField(step)] = button.dataset.choiceId; syncValueToSite(stepField(step), button.dataset.choiceId); renderExperience(); }));
  $$(".product-card").forEach(button => button.addEventListener("click", () => { state.values.selected_product = button.dataset.productId; renderExperience(); postToSite({ type: "human-mode-product", product_id: button.dataset.productId }); }));
  $("#stepInput")?.addEventListener("input", event => { state.values[stepField(step)] = event.target.value; syncValueToSite(stepField(step), event.target.value); });
  $("#stepDate")?.addEventListener("change", event => { state.values.eligibility_start_date = event.target.value; syncValueToSite("eligibility_start_date", event.target.value); });
  $$(".source-button").forEach(button => button.addEventListener("click", () => showSource(step.source_refs[Number(button.dataset.sourceIndex)])));
  $("#askSupportButton")?.addEventListener("click", () => openSupport(step));
  $("#inspectGraphButton")?.addEventListener("click", () => setView("graph"));
  $("#backStepButton")?.addEventListener("click", () => { if (state.currentStep > 0) { state.currentStep -= 1; renderExperience(); } });
  $("#nextStepButton")?.addEventListener("click", () => advance(step));
}
function validateStep(step) {
  const field = stepField(step);
  if (step.input_type === "text" && step.required) {
    const value = String(state.values[field] || "").trim();
    if (!value || (step.metadata?.pattern && !(new RegExp(step.metadata.pattern)).test(value))) { $("#stepInput")?.setAttribute("aria-invalid", "true"); toast("Enter the requested value before continuing."); return false; }
  }
  if (step.input_type === "choice" && field && !state.values[field]) { toast("Choose one option before continuing."); return false; }
  if (step.input_type === "product_grid" && !state.values.selected_product) { toast("Choose one product before continuing."); return false; }
  if (step.input_type === "summary" && !selectedProduct()) { toast("Choose a product first."); return false; }
  return true;
}
function advance(step) {
  if (!validateStep(step)) return;
  if (state.currentStep < state.experience.steps.length - 1) { state.currentStep += 1; renderExperience(); return; }
  openGuard(step.action_id);
}

function openSupport(step) {
  state.pendingSupportNode = step.source_node_ids.includes("info.benefit_start_date") ? "info.benefit_start_date" : step.source_node_ids[0];
  $("#supportScopeTitle").textContent = step.title; $("#supportConsent").checked = false; $("#supportDialog").showModal();
}
async function sendSupportShare(event) {
  event.preventDefault();
  try {
    const share = await api("/api/support/share", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, contact: $("#supportContact").value, share_type: "single_question", node_ids: [state.pendingSupportNode], note: $("#supportNote").value, consent_confirmed: $("#supportConsent").checked }) });
    if (!share.accepted) { toast(share.reasons.join(" ")); return; }
    state.supporterShares.push(share); $("#supportDialog").close(); toast(`Scoped share created for ${$("#supportContact").value}; expires in ${share.expires_in_minutes} minutes.`);
  } catch (error) { toast(`Share failed: ${error.message}`); }
}

function guardPairs() {
  if (state.scenario === "toy") { const p = selectedProduct(), m = p?.metadata || {}; return [["Selected product", p?.label || "—"], ["Total price", p ? money(m.price) : "—"], ["Data shared", "Selected product and supervised-session rules"], ["Authority", "Request only — no purchase"]]; }
  return [["Card number", state.values.card_number || "—"], ["Eligibility", state.values.eligibility_basis || "—"], ["Evidence date", "2026-06-01"], ["Optional phone", state.values.phone?.trim() || "Omitted"], ["Data shared", "Application fields and eligibility letter"]];
}
function openGuard(actionId) {
  state.pendingAction = actionId; $("#guardReviewCheck").checked = false; $("#guardAcknowledgeCheck").checked = false;
  $("#guardSummary").innerHTML = `<div class="guard-values">${guardPairs().map(([label, value]) => `<div class="guard-value"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join("")}</div>`;
  $("#guardConsequence").textContent = currentStep()?.consequence || (state.scenario === "toy" ? "Dad receives one request. No purchase occurs." : "MetroLink receives the application and supporting information.");
  $("#guardDialog").showModal();
}
async function createReceipt(outcome, actionId) {
  const product = selectedProduct();
  const values = state.scenario === "toy" ? { selected_product: product?.id, product_label: product?.label, price: product?.metadata?.price, seller: product?.metadata?.seller } : { ...state.values };
  const disclosures = state.scenario === "toy" ? ["selected product", "supervised-session rules"] : ["transit card number", "eligibility basis", "eligibility letter", "eligibility start date", ...(state.values.phone?.trim() ? ["phone number"] : [])];
  return api("/api/receipt", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, action_id: actionId, outcome, values, disclosures, supporter_shares: state.supporterShares, source_node_ids: currentStep()?.source_node_ids || [] }) });
}
async function confirmGuardAction(event) {
  event.preventDefault();
  try {
    const decision = await api("/api/guard", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, action_id: state.pendingAction, review_complete: $("#guardReviewCheck").checked, user_acknowledged: $("#guardAcknowledgeCheck").checked, supervisor_approved: false }) });
    if (!decision.allowed) { toast(decision.reasons.join(" ")); return; }
    $("#guardDialog").close();
    if (state.scenario === "toy") { state.receipt = await createReceipt("request_sent", "action.send_parent_request"); showParentReview(); }
    else { state.receipt = await createReceipt("simulated_submitted", "action.submit_application"); showReceipt(); postToSite({ type: "human-mode-submitted" }); }
  } catch (error) { toast(`Action failed: ${error.message}`); }
}
function showParentReview() {
  const p = selectedProduct(), m = p.metadata || {};
  $("#parentSummary").innerHTML = `<div class="parent-product"><img src="${escapeHtml(p.image)}" alt=""><div><h3>${escapeHtml(p.label)}</h3><p><strong>${money(m.price)}</strong> · ${escapeHtml(m.seller)}</p><p>${escapeHtml(m.shipping)}</p><p>${m.sponsored ? "Sponsored result — disclosed" : "Not sponsored"} · ${m.recurring ? "Recurring charge" : "No recurring charge"}</p></div></div>`;
  $("#parentDialog").showModal();
}
async function parentApprove(event) { event.preventDefault(); $("#parentDialog").close(); state.receipt = await createReceipt("parent_approved", "action.send_parent_request"); showReceipt(); postToSite({ type: "human-mode-parent-approved" }); }
function parentDecline(event) { event.preventDefault(); $("#parentDialog").close(); toast("Dad declined the request. No purchase occurred."); }
function showReceipt() {
  const r = state.receipt;
  $("#receiptContent").innerHTML = `<div class="receipt-banner"><strong>${escapeHtml(r.statement)}</strong><span>${escapeHtml(new Date(r.created_at).toLocaleString())}</span></div><div class="receipt-section"><h3>Values and outcome</h3><pre>${escapeHtml(JSON.stringify({ outcome: r.outcome, values: r.values, disclosures: r.disclosures }, null, 2))}</pre></div><div class="receipt-section"><h3>Integrity SHA-256</h3><div class="integrity">${escapeHtml(r.integrity_sha256)}</div></div>`;
  $("#receiptDialog").showModal();
}

function syncPassportForm() {
  $("#passportLanguage").value = state.passport.language; $("#passportDensity").value = state.passport.instruction_density; $("#passportSteps").value = String(state.passport.steps_visible); $("#passportConfirmation").value = state.passport.confirmation_level; $("#passportAudio").checked = state.passport.audio_support; $("#passportSymbols").checked = state.passport.symbol_support !== "off"; $("#passportShare").checked = state.passport.support_permissions.allow_single_question_share; $("#passportMotion").checked = state.passport.reduced_motion;
}
function savePassport(event) {
  event.preventDefault(); state.passport.language = $("#passportLanguage").value; state.passport.instruction_density = $("#passportDensity").value; state.passport.steps_visible = Number($("#passportSteps").value); state.passport.confirmation_level = $("#passportConfirmation").value; state.passport.audio_support = $("#passportAudio").checked; state.passport.symbol_support = $("#passportSymbols").checked ? "optional" : "off"; state.passport.support_permissions.allow_single_question_share = $("#passportShare").checked; state.passport.reduced_motion = $("#passportMotion").checked; document.body.classList.toggle("reduce-motion", state.passport.reduced_motion); $("#passportDialog").close(); toast("Your interaction preferences were saved in this browser session."); if (state.experience) compileExperience({ preserveValues: true, preservePosition: true, quiet: true });
}

async function switchMode(mode) {
  if (!mode || mode === state.mode) return;
  state.mode = mode;
  updateActiveButtons();
  if (!state.experience) { renderEmptyState(); return; }
  const transition = $("#modeTransition");
  $("#modeTransitionMark").textContent = mode === "clearstep" ? "1" : mode === "picturepath" ? "◫" : mode === "focus" ? "◎" : "◇";
  $("#modeTransitionLabel").textContent = `For ${modeLabels[mode]}`;
  transition.hidden = false;
  transition.classList.remove("is-visible");
  void transition.offsetWidth;
  transition.classList.add("is-visible");
  document.body.classList.add("is-mode-switching");
  try { await compileExperience({ preserveValues: true, preservePosition: true, quiet: true }); }
  finally {
    window.setTimeout(() => { transition.classList.remove("is-visible"); transition.hidden = true; document.body.classList.remove("is-mode-switching"); }, 560);
  }
}

function groupGraphNodes(nodes) {
  const lanes = { "Goal & inputs": [], "Choices & evidence": [], "Validation & disclosure": [], "Actions & consequences": [] };
  nodes.forEach(node => { if (["goal", "information"].includes(node.kind)) lanes["Goal & inputs"].push(node); else if (["decision", "document", "support"].includes(node.kind)) lanes["Choices & evidence"].push(node); else if (["validation", "disclosure"].includes(node.kind)) lanes["Validation & disclosure"].push(node); else lanes["Actions & consequences"].push(node); });
  return lanes;
}
async function renderGraph() {
  const canvas = $("#graphCanvas"); if (!canvas) return;
  try {
    const graph = state.experience?.graph || await api(`/api/graph/${state.scenario}`);
    if (!graph.nodes.some(node => node.id === state.selectedGraphNode)) state.selectedGraphNode = graph.nodes[0]?.id || null;
    const lanes = groupGraphNodes(graph.nodes);
    canvas.innerHTML = `<div class="graph-lanes">${Object.entries(lanes).map(([label, nodes]) => `<section class="graph-lane"><h3>${escapeHtml(label)}</h3>${nodes.map(node => `<button type="button" class="graph-node ${state.selectedGraphNode === node.id ? "is-selected" : ""}" data-node-id="${escapeHtml(node.id)}"><strong>${escapeHtml(node.title)}</strong><small><span>${escapeHtml(node.kind)}</span><span class="risk-pill risk-${escapeHtml(node.risk)}">${escapeHtml(node.risk)}</span></small></button>`).join("") || `<div class="inspector-empty">No nodes</div>`}</section>`).join("")}</div>`;
    $$(".graph-node", canvas).forEach(button => button.addEventListener("click", () => { state.selectedGraphNode = button.dataset.nodeId; renderGraphInspector(graph, state.selectedGraphNode); renderGraph(); }));
    if (state.selectedGraphNode) renderGraphInspector(graph, state.selectedGraphNode);
  } catch (error) { canvas.innerHTML = `<div class="loading-card">Could not load graph: ${escapeHtml(error.message)}</div>`; }
}
function renderGraphInspector(graph, nodeId) {
  const node = graph.nodes.find(item => item.id === nodeId); if (!node) return; state.selectedGraphNode = node.id;
  $("#graphInspector").innerHTML = `<div class="eyebrow">${escapeHtml(node.kind)} · ${node.required ? "required" : "optional"}</div><h2 class="inspector-title">${escapeHtml(node.title)}</h2><p>${escapeHtml(node.description || "")}</p><div class="inspector-section"><h4>Risk and action state</h4><p><strong>${escapeHtml(node.risk.toUpperCase())}</strong> · ${node.reversible ? "Reversible" : "Not reversible"}</p>${node.consequence ? `<p>${escapeHtml(node.consequence)}</p>` : ""}</div><div class="inspector-section"><h4>Dependencies</h4>${node.dependencies.length ? `<ul>${node.dependencies.map(id => `<li>${escapeHtml(id)}</li>`).join("")}</ul>` : `<p>None</p>`}</div><div class="inspector-section"><h4>Data disclosed</h4>${node.data_disclosed.length ? `<ul>${node.data_disclosed.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : `<p>None declared</p>`}</div><div class="inspector-section"><h4>Source evidence</h4>${node.source_refs.length ? node.source_refs.map((ref, i) => `<button type="button" class="source-button inspector-source" data-ref-index="${i}">↗ ${escapeHtml(ref.label)}</button>`).join(" ") : `<p>No direct source reference.</p>`}</div>`;
  $$(".inspector-source").forEach(button => button.addEventListener("click", () => showSource(node.source_refs[Number(button.dataset.refIndex)])));
}
async function renderStudio() {
  const content = $("#studioContent"); if (!content) return; content.innerHTML = `<div class="loading-card">Loading website evidence…</div>`;
  try {
    const data = await api(`/api/studio/${state.scenario}`), a = data.analytics, delta = a.completion_after - a.completion_before;
    content.innerHTML = `<div class="kpi-grid"><div class="kpi-card"><span>Demo sessions</span><strong>${a.sample_sessions}</strong><em>Synthetic evidence</em></div><div class="kpi-card"><span>Completion before</span><strong>${a.completion_before}%</strong><em>Original task</em></div><div class="kpi-card"><span>Completion with Human Mode</span><strong>${a.completion_after}%</strong><em>Illustrative target</em></div><div class="kpi-card"><span>Completion delta</span><strong>+${delta}</strong><em>Points</em></div></div><div class="studio-grid"><article class="studio-card"><h2>Where the task creates friction</h2><p>These metrics are synthetic and included to show the website-side product.</p><div class="friction-list">${a.friction_points.map(item => `<div class="friction-item"><div class="friction-head"><strong>${escapeHtml(item.label)}</strong><span>${item.affected_pct}%</span></div><div class="friction-bar"><span style="width:${item.affected_pct}%"></span></div><p>${escapeHtml(item.recommendation)}</p></div>`).join("")}</div><div class="privacy-note"><strong>Privacy boundary:</strong> ${escapeHtml(data.privacy.reporting)}. Individual passports and diagnoses are never shared with the site.</div></article><article class="studio-card"><h2>Generated human-mode.json</h2><p>Partner sites can publish authoritative task semantics instead of forcing the runtime to infer everything.</p><pre class="code-block">${escapeHtml(JSON.stringify(data.manifest, null, 2))}</pre></article></div>`;
  } catch (error) { content.innerHTML = `<div class="loading-card">Could not load Studio: ${escapeHtml(error.message)}</div>`; }
}

const demoScenes = [
  {
    duration: 8, kicker: "The problem", title: "The web expects every person to adapt.",
    text: "Dense language, unfamiliar conventions, and hidden consequences turn ordinary tasks into barriers.",
    caption: ["The problem", "One interface still expects every person to adapt."], focus: ".site-panel",
    action: async () => { if (state.scenario !== "transit") setScenario("transit"); else resetJourney(); setView("journey"); await sleep(180); },
  },
  {
    duration: 8, kicker: "The shift", title: "Human Mode compiles the task—not just the text.",
    text: "The runtime maps goals, evidence, required choices, optional data, and consequential actions.",
    caption: ["The shift", "Rebuild the path. Preserve the task."], focus: ".adaptive-panel",
    action: async () => { state.mode = "clearstep"; updateActiveButtons(); await compileExperience({ demo: true, quiet: true }); },
  },
  {
    duration: 7, kicker: "Source-linked guidance", title: "Every decision remains connected to evidence.",
    text: "ClearStep presents one decision while the exact source location lights up beside it.",
    caption: ["ClearStep", "One clear decision. One visible source."], focus: ".step-card",
    action: async () => { state.currentStep = 0; state.values.card_number = "0482917356"; syncValueToSite("card_number", state.values.card_number); renderExperience(); },
  },
  {
    duration: 7, kicker: "Meaning preserved", title: "Required, optional, and consequential stay distinct.",
    text: "The adapted interface cannot silently change eligibility, invent a field, or promote an optional answer.",
    caption: ["Meaning preserved", "The new interface cannot change the transaction."], focus: ".evidence-ribbon",
    action: async () => { state.currentStep = 1; state.values.eligibility_basis = "eligibility_letter"; syncValueToSite("eligibility_basis", "eligibility_letter"); renderExperience(); },
  },
  {
    duration: 8, kicker: "Supported decisions", title: "Ask for help without surrendering the whole task.",
    text: "Only one question and one ActionGraph node are shared, for thirty minutes, after explicit consent.",
    caption: ["Supported decision-making", "Share one question—not the whole application."], focus: "#supportDialog",
    action: async () => { state.currentStep = 2; renderExperience(); await sleep(250); openSupport(currentStep()); },
  },
  {
    duration: 8, kicker: "Human approval", title: "Nothing consequential leaves without review.",
    text: "Deterministic code—not model confidence—guards submission, payment, deletion, and disclosure.",
    caption: ["Action guard", "The model can explain. Only the person can approve."], focus: "#guardDialog",
    action: async () => { closeAllDialogs(); state.values.phone = ""; state.currentStep = 4; renderExperience(); await sleep(180); openGuard("action.submit_application"); },
  },
  {
    duration: 8, kicker: "Curb-cut expansion", title: "One task model can serve a very different person.",
    text: "PicturePath turns a crowded marketplace into a visual, spoken, parent-supervised request flow.",
    caption: ["One engine, many interfaces", "Now compile for a pre-reader."], focus: ".adaptive-panel",
    action: async () => { closeAllDialogs(); setScenario("toy"); setView("journey"); await sleep(260); await compileExperience({ demo: true, quiet: true }); },
  },
  {
    duration: 8, kicker: "PicturePath", title: "The child chooses. Dad keeps transaction authority.",
    text: "Products are filtered by the parent’s declared rules; price, seller, sponsorship, and delivery stay visible.",
    caption: ["PicturePath", "Choose with pictures and spoken cues."], focus: ".product-grid",
    action: async () => { state.values.category = "space"; state.values.selected_product = "moon_rocket"; state.currentStep = 1; renderExperience(); postToSite({ type: "human-mode-product", product_id: "moon_rocket" }); },
  },
  {
    duration: 7, kicker: "Authority boundary", title: "Request is allowed. Purchase is technically blocked.",
    text: "No payment, checkout, address, or account capability exists inside the child experience.",
    caption: ["Trust", "Request only. Purchase authority: blocked."], focus: ".trust-list",
    action: async () => { state.currentStep = 3; renderExperience(); },
  },
  {
    duration: 7, kicker: "Inspectable architecture", title: "The interface is generated from an ActionGraph.",
    text: "Judges can inspect provenance, dependencies, disclosure, reversibility, and blocked actions.",
    caption: ["ActionGraph", "Meaning before interface."], focus: ".graph-layout",
    action: async () => { closeAllDialogs(); state.selectedGraphNode = "action.purchase_item"; setView("graph"); await renderGraph(); },
  },
  {
    duration: 7, kicker: "Platform flywheel", title: "Websites see friction—not diagnoses.",
    text: "Aggregated evidence becomes source-level recommendations and an authoritative human-mode.json manifest.",
    caption: ["Human Mode Studio", "Help the website remove the barrier permanently."], focus: ".studio-grid",
    action: async () => { setView("studio"); await renderStudio(); },
  },
  {
    duration: 7, kicker: "The thesis", title: "Responsive design for the person using the screen.",
    text: "ClearStep is the launch wedge. Human Mode is the missing adaptive runtime for the web.",
    caption: ["Human Mode", "Responsive design taught websites to adapt to screens. We adapt them to people."], focus: ".platform-hero",
    action: async () => { setView("about"); await sleep(180); },
  },
];

const demoTotalDuration = demoScenes.reduce((sum, scene) => sum + scene.duration, 0);
function closeAllDialogs() { $$('dialog[open]').forEach(dialog => dialog.close()); }
function clearDemoFocus() { $$(".demo-focus").forEach(node => node.classList.remove("demo-focus")); }
function focusDemoTarget(selector) {
  clearDemoFocus();
  if (!selector) return;
  const target = $(selector);
  if (!target) return;
  target.classList.add("demo-focus");
  if (!target.matches("dialog")) target.scrollIntoView({ behavior: state.passport.reduced_motion ? "auto" : "smooth", block: "center" });
}
function setStageCaption(kicker, title) {
  $("#stageCaptionKicker").textContent = kicker;
  $("#stageCaptionTitle").textContent = title;
  $("#stageCaption").hidden = false;
}
function updateDirector(scene, index) {
  const elapsed = demoScenes.slice(0, index).reduce((sum, item) => sum + item.duration, 0);
  $("#directorScene").textContent = `${String(index + 1).padStart(2, "0")} / ${String(demoScenes.length).padStart(2, "0")}`;
  $("#directorKicker").textContent = scene.kicker;
  $("#directorTitle").textContent = scene.title;
  $("#directorText").textContent = scene.text;
  $("#directorProgress").style.width = `${Math.min(100, ((elapsed + scene.duration * .12) / demoTotalDuration) * 100)}%`;
  setStageCaption(scene.caption[0], scene.caption[1]);
}
function scheduleDemoAdvance() {
  window.clearTimeout(state.demo.timer);
  if (!state.demo.active || state.demo.paused) return;
  const scene = demoScenes[state.demo.index];
  state.demo.timer = window.setTimeout(() => {
    if (state.demo.index >= demoScenes.length - 1) stopDemo(true);
    else runDemoScene(state.demo.index + 1);
  }, scene.duration * 1000 * state.demo.speed);
}
async function runDemoScene(index) {
  if (!state.demo.active) return;
  window.clearTimeout(state.demo.timer);
  state.demo.index = Math.max(0, Math.min(index, demoScenes.length - 1));
  closeAllDialogs();
  clearDemoFocus();
  const scene = demoScenes[state.demo.index];
  updateDirector(scene, state.demo.index);
  try {
    await scene.action();
    await sleep(state.passport.reduced_motion ? 10 : 120);
    focusDemoTarget(scene.focus);
  } catch (error) {
    toast(`Demo scene failed: ${error.message}`);
    stopDemo(true);
    return;
  }
  scheduleDemoAdvance();
}
function startDemo() {
  if (state.demo.active) return;
  state.demo.active = true;
  state.demo.paused = false;
  state.demo.index = 0;
  document.body.classList.add("is-demo-playing");
  $("#demoDirector").hidden = false;
  $("#stageCaption").hidden = false;
  $("#directorPause").textContent = "Ⅱ";
  $("#directorPause").setAttribute("aria-label", "Pause demo");
  runDemoScene(0);
}
function stopDemo(keepScene = true) {
  window.clearTimeout(state.demo.timer);
  state.demo.active = false;
  state.demo.paused = false;
  closeAllDialogs();
  clearDemoFocus();
  document.body.classList.remove("is-demo-playing");
  $("#demoDirector").hidden = true;
  $("#stageCaption").hidden = true;
  if (!keepScene) { setScenario("transit"); setView("journey"); }
}
function toggleDemoPause() {
  if (!state.demo.active) return;
  state.demo.paused = !state.demo.paused;
  $("#directorPause").textContent = state.demo.paused ? "▶" : "Ⅱ";
  $("#directorPause").setAttribute("aria-label", state.demo.paused ? "Resume demo" : "Pause demo");
  if (state.demo.paused) window.clearTimeout(state.demo.timer);
  else scheduleDemoAdvance();
}
function nextDemoScene() { if (state.demo.active) runDemoScene(Math.min(demoScenes.length - 1, state.demo.index + 1)); }
function previousDemoScene() { if (state.demo.active) runDemoScene(Math.max(0, state.demo.index - 1)); }

async function initCapabilities() {
  try {
    await api("/api/health"); $("#serverStatus").textContent = "Runtime online"; $("#serverDot").classList.add("is-ok"); state.capabilities = await api("/api/capabilities");
    if (state.capabilities.live_ai_available) { $("#aiStatus").textContent = `${state.capabilities.model} live`; $("#aiDot").classList.add("is-ok"); $("#liveAiToggle").disabled = false; }
    else { $("#aiStatus").textContent = "GPT‑5.6 adapter ready · fixture mode"; $("#liveAiToggle").disabled = true; $("#liveAiToggle").checked = false; }
  } catch (error) { $("#serverStatus").textContent = "Runtime unavailable"; toast(`Server connection failed: ${error.message}`); }
}
function bindGlobalEvents() {
  $$(".scenario-button").forEach(button => button.addEventListener("click", () => setScenario(button.dataset.scenario)));
  $$(".nav-button").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
  $$(".mode-button").forEach(button => button.addEventListener("click", () => switchMode(button.dataset.mode)));
  $("#activateButton").addEventListener("click", compileExperience); $("#showcaseButton").addEventListener("click", startDemo); $("#passportButton").addEventListener("click", () => { syncPassportForm(); $("#passportDialog").showModal(); }); $("#savePassportButton").addEventListener("click", savePassport); $("#sendSupportButton").addEventListener("click", sendSupportShare); $("#confirmActionButton").addEventListener("click", confirmGuardAction); $("#parentApproveButton").addEventListener("click", parentApprove); $("#parentDeclineButton").addEventListener("click", parentDecline);
  $("#copyReceiptButton").addEventListener("click", async event => { event.preventDefault(); if (!state.receipt) return; try { await navigator.clipboard.writeText(JSON.stringify(state.receipt, null, 2)); toast("Receipt JSON copied."); } catch (_) { toast("Clipboard access is unavailable."); } });
  $("#directorPause").addEventListener("click", toggleDemoPause); $("#directorNext").addEventListener("click", nextDemoScene); $("#directorPrevious").addEventListener("click", previousDemoScene); $("#directorClose").addEventListener("click", () => stopDemo(true));
  window.addEventListener("keydown", event => { if (!state.demo.active) return; if (event.key === "Escape") stopDemo(true); if (event.key === " ") { event.preventDefault(); toggleDemoPause(); } });
  window.addEventListener("message", event => { if (event.origin !== window.location.origin) return; if (event.data?.type === "demo-ready") postToSite({ type: "human-mode-state", active: Boolean(state.experience), mode: state.mode }); });
}
async function init() {
  bindGlobalEvents(); syncPassportForm(); updateActiveButtons(); renderEmptyState(); await initCapabilities();
  window.HumanModeDemo = { start: startDemo, stop: stopDemo, next: nextDemoScene, previous: previousDemoScene, scenes: demoScenes.length, duration: demoTotalDuration };
  if (new URLSearchParams(window.location.search).get("autoplay") === "1") window.setTimeout(startDemo, 450);
}
init();
