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
  speech: {
    token: 0, queue: [], utterance: null, button: null,
    active: false, pending: false, voiceWaitCancel: null, watchdog: null, onComplete: null,
  },
  picturePath: { setupComplete: false, childSession: false, reviewerRole: "Parent or caregiver", ruleSet: "science_space" },
  demo: {
    active: false, paused: false, muted: false, index: 0, timer: null,
    sceneToken: 0, minimumElapsed: false, narrationDone: false,
    speed: Math.max(0.05, Number(new URLSearchParams(window.location.search).get("demoSpeed") || 1)),
  },
  passport: {
    language: "en-CA", instruction_density: "low", steps_visible: 1,
    audio_support: true, symbol_support: "optional", confirmation_level: "explicit",
    reduced_motion: false,
    support_permissions: {
      default: "none", allow_single_question_share: true, allow_single_field_share: true,
      allow_document_excerpt_share: false, allowed_contacts: ["Trusted person", "Another trusted person"],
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
function reducedFareReason() {
  return ({ eligibility_letter: "Approved letter for the reduced fare", disability_assistance: "Disability assistance", not_sure: "Not sure" })[state.values.eligibility_basis] || "Not selected";
}
function sleep(ms) { return new Promise(resolve => window.setTimeout(resolve, ms)); }
function toast(message) { const item = document.createElement("div"); item.className = "toast"; item.textContent = message; $("#toastRegion").append(item); setTimeout(() => item.remove(), 3600); }
function postToSite(message) { $("#siteFrame")?.contentWindow?.postMessage(message, window.location.origin); }
function syncValueToSite(field, value) { postToSite({ type: "human-mode-field", field, value }); }
function speechAvailable() {
  return Boolean(state.passport.audio_support && window.speechSynthesis && window.SpeechSynthesisUtterance);
}
function speechChunks(text, maxLength = 160) {
  const normalized = String(text || "").replace(/\s+/g, " ").trim();
  if (!normalized) return [];
  const sentences = normalized.match(/[^.!?]+(?:[.!?]+|$)/g) || [normalized];
  const chunks = [];
  let current = "";
  const flush = () => { if (current) chunks.push(current); current = ""; };
  sentences.map(item => item.trim()).filter(Boolean).forEach(sentence => {
    if (sentence.length <= maxLength) {
      const combined = current ? `${current} ${sentence}` : sentence;
      if (combined.length <= maxLength) current = combined;
      else { flush(); current = sentence; }
      return;
    }
    flush();
    sentence.split(" ").forEach(word => {
      if (!current || `${current} ${word}`.length <= maxLength) current = current ? `${current} ${word}` : word;
      else { flush(); current = word; }
    });
    flush();
  });
  flush();
  return chunks;
}
function normalizeSpeechLocale(value) {
  return String(value || "").replaceAll("_", "-").trim().toLowerCase();
}
function chooseSpeechVoice(voices, language = state.passport.language) {
  const available = [...(voices || [])].filter(voice => voice && voice.lang);
  if (!available.length) return null;
  const target = normalizeSpeechLocale(language);
  const family = target.split("-")[0];
  return available.find(voice => normalizeSpeechLocale(voice.lang) === target)
    || available.find(voice => normalizeSpeechLocale(voice.lang).split("-")[0] === family)
    || available.find(voice => voice.default)
    || available[0];
}
function waitForSpeechVoice(token, timeoutMs = 450) {
  const engine = window.speechSynthesis;
  const current = engine?.getVoices?.() || [];
  if (current.length) return Promise.resolve(chooseSpeechVoice(current));
  return new Promise(resolve => {
    let settled = false;
    const onVoicesChanged = () => {
      const voices = engine?.getVoices?.() || [];
      if (voices.length) settle(chooseSpeechVoice(voices));
    };
    const cleanup = () => {
      window.clearTimeout(timer);
      engine?.removeEventListener?.("voiceschanged", onVoicesChanged);
      if (state.speech.voiceWaitCancel === cancelWait) state.speech.voiceWaitCancel = null;
    };
    const settle = voice => {
      if (settled) return;
      settled = true;
      cleanup();
      resolve(token === state.speech.token ? voice : null);
    };
    const cancelWait = () => settle(null);
    const timer = window.setTimeout(() => settle(chooseSpeechVoice(engine?.getVoices?.() || [])), timeoutMs);
    state.speech.voiceWaitCancel = cancelWait;
    engine?.addEventListener?.("voiceschanged", onVoicesChanged);
  });
}
function updateSpeechButton(button, active) {
  if (!button) return;
  if (!button.dataset.idleLabel) button.dataset.idleLabel = button.textContent.trim() || "Read";
  button.textContent = active ? "Stop" : button.dataset.idleLabel;
  button.setAttribute("aria-label", active ? "Stop reading" : "Read this step aloud");
  button.setAttribute("aria-pressed", String(active));
}
function clearSpeechWatchdog() {
  window.clearTimeout(state.speech.watchdog);
  state.speech.watchdog = null;
}
function finishSpeech(token, status = "ended") {
  if (token !== state.speech.token) return;
  const onComplete = state.speech.onComplete;
  clearSpeechWatchdog();
  updateSpeechButton(state.speech.button, false);
  state.speech.queue = [];
  state.speech.utterance = null;
  state.speech.button = null;
  state.speech.active = false;
  state.speech.pending = false;
  state.speech.voiceWaitCancel = null;
  state.speech.onComplete = null;
  onComplete?.(status);
}
function stopSpeaking() {
  const ownsSpeech = state.speech.active || state.speech.pending || state.speech.queue.length
    || state.speech.utterance || state.speech.button || state.speech.voiceWaitCancel;
  if (!ownsSpeech) return false;
  const button = state.speech.button;
  const shouldCancelEngine = Boolean(state.speech.active && state.speech.utterance);
  const cancelVoiceWait = state.speech.voiceWaitCancel;
  state.speech.token += 1;
  clearSpeechWatchdog();
  state.speech.queue = [];
  state.speech.utterance = null;
  state.speech.button = null;
  state.speech.active = false;
  state.speech.pending = false;
  state.speech.voiceWaitCancel = null;
  state.speech.onComplete = null;
  cancelVoiceWait?.();
  if (shouldCancelEngine) window.speechSynthesis?.cancel?.();
  updateSpeechButton(button, false);
  return true;
}
function speak(text, options = {}) {
  if (state.speech.active || state.speech.pending || state.speech.queue.length || state.speech.utterance) stopSpeaking();
  if (!speechAvailable()) {
    if (!options.silentUnavailable) toast("Spoken instructions are unavailable. You can still read the captions.");
    options.onComplete?.("unavailable");
    return false;
  }
  const queue = speechChunks(text);
  if (!queue.length) return false;
  state.speech.token += 1;
  const token = state.speech.token;
  state.speech.queue = queue;
  state.speech.button = options.button || null;
  state.speech.pending = true;
  state.speech.onComplete = options.onComplete || null;
  updateSpeechButton(state.speech.button, true);
  const next = voice => {
    if (token !== state.speech.token) return;
    state.speech.pending = false;
    const chunk = state.speech.queue.shift();
    if (!chunk) { finishSpeech(token, "ended"); return; }
    const utterance = new SpeechSynthesisUtterance(chunk);
    if (voice) utterance.voice = voice;
    utterance.lang = voice?.lang || state.passport.language;
    utterance.rate = .9;
    utterance.onend = () => {
      if (token !== state.speech.token || state.speech.utterance !== utterance) return;
      clearSpeechWatchdog();
      state.speech.active = false;
      state.speech.utterance = null;
      next(voice);
    };
    utterance.onerror = () => {
      if (token !== state.speech.token || state.speech.utterance !== utterance) return;
      clearSpeechWatchdog();
      state.speech.active = false;
      state.speech.utterance = null;
      finishSpeech(token, "error");
      if (!options.silentUnavailable) toast("Spoken instructions stopped. The full text remains on screen.");
    };
    state.speech.utterance = utterance;
    state.speech.active = true;
    const wordCount = chunk.split(/\s+/).filter(Boolean).length;
    const watchdogMs = Math.max(12000, wordCount * 1000);
    state.speech.watchdog = window.setTimeout(() => {
      if (token !== state.speech.token || state.speech.utterance !== utterance) return;
      window.speechSynthesis?.cancel?.();
      state.speech.active = false;
      state.speech.utterance = null;
      finishSpeech(token, "stalled");
      if (!options.silentUnavailable) toast("Spoken instructions stopped. The full text remains on screen.");
    }, watchdogMs);
    try { window.speechSynthesis.speak(utterance); }
    catch (_) {
      clearSpeechWatchdog();
      state.speech.active = false;
      state.speech.utterance = null;
      finishSpeech(token, "error");
      if (!options.silentUnavailable) toast("Spoken instructions stopped. The full text remains on screen.");
    }
  };
  waitForSpeechVoice(token).then(voice => {
    if (token !== state.speech.token) return;
    next(voice);
  });
  return true;
}
function stepSpeechText(step) {
  const parts = [step?.title, step?.prompt, step?.help_text, step?.consequence]
    .map(item => String(item || "").replace(/\s+/g, " ").trim())
    .filter(Boolean);
  return [...new Set(parts)].map(item => /[.!?]$/.test(item) ? item : `${item}.`).join(" ");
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
    toast("Highlighted the matching part of the original page.");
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
  $("#controlBar").hidden = view !== "journey";
  $$('[data-view-panel]').forEach(panel => { const active = panel.dataset.viewPanel === view; panel.hidden = !active; panel.classList.toggle("is-active", active); });
  if (view === "graph") renderGraph();
  if (view === "studio") renderStudio();
}
function renderEmptyState() {
  const label = modeLabels[state.mode] || "Human Mode";
  if (state.scenario === "toy" && state.mode === "picturepath") {
    $("#adaptiveContent").innerHTML = `<div class="empty-state picturepath-intro">
      <div class="empty-kicker">PicturePath concept preview</div>
      <h2>Try a supervised child view.</h2>
      <p>This idea still needs testing with children. An adult sets the rules first and reviews the choice on this device.</p>
      <div class="scope-box"><span class="scope-icon" aria-hidden="true">✓</span><div><strong>No real request or purchase</strong><p>The preview does not collect a child's name, send anything, or buy anything.</p></div></div>
      <div class="empty-actions"><button class="primary-button" type="button" id="emptyActivateButton">Adult setup</button><span class="empty-note">A grown-up can end the preview at any time.</span></div>
    </div>`;
    $("#emptyActivateButton")?.addEventListener("click", openPicturePathSetup);
    return;
  }
  const journey = state.scenario === "toy" ? "a supervised toy choice" : "a transit-card renewal";
  $("#adaptiveContent").innerHTML = `<div class="empty-state">
    <div class="empty-kicker">${escapeHtml(label)} is ready</div>
    <h2>See this task in clearer steps.</h2>
    <p>This saved demo already contains the steps for ${escapeHtml(journey)}. Human Mode keeps the sample task unchanged and shows one clearer path.</p>
    <div class="empty-modes" aria-label="What Human Mode will do">
      <div class="empty-mode"><span>01</span><strong>Use the saved task</strong><small>This demo does not read a live website.</small></div>
      <div class="empty-mode"><span>02</span><strong>Show clear steps</strong><small>Using the view you chose.</small></div>
      <div class="empty-mode"><span>03</span><strong>Review what is planned</strong><small>Nothing is sent from this demo.</small></div>
    </div>
    <div class="empty-actions"><button class="primary-button" type="button" id="emptyActivateButton">Show clearer view</button><span class="empty-note"><span aria-hidden="true">✓</span> No medical guesses. No real sending or buying.</span></div>
  </div>`;
  $("#emptyActivateButton")?.addEventListener("click", compileExperience);
}
function resetJourney() {
  state.experience = null; state.currentStep = 0; state.values = {}; state.supporterShares = []; state.receipt = null; state.pendingAction = null;
  state.picturePath.childSession = false;
  document.body.classList.remove("is-compiled", "is-compiling", "just-compiled", "is-mode-switching", "is-child-session");
  $("#verificationBadge").hidden = true;
  $("#evidenceRibbon").hidden = true;
  postToSite({ type: "human-mode-clear-highlight" });
  renderEmptyState();
}
function setScenario(scenario) {
  if (!scenarioConfig[scenario]) return;
  state.scenario = scenario; state.mode = scenarioConfig[scenario].recommended; state.selectedGraphNode = null;
  if (scenario === "toy") state.picturePath.setupComplete = false;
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
      <div class="eyebrow">Preparing ${escapeHtml(label)}</div>
      <h2>Preparing the saved demo.</h2>
      <p>Human Mode uses saved task steps, matches them with the sample page, and cannot use its buttons.</p>
      <div class="compile-steps" aria-label="How Human Mode prepares this view">
        <div class="compile-step"><span>1</span><strong>Load the saved task and required choices</strong><em>loaded</em></div>
        <div class="compile-step"><span>2</span><strong>Match each step with the sample page</strong><em>matched</em></div>
        <div class="compile-step"><span>3</span><strong>Keep optional items optional</strong><em>checked</em></div>
        <div class="compile-step"><span>4</span><strong>Show the ${escapeHtml(label)} view</strong><em>ready</em></div>
      </div>
    </div>
  </div>`;
}

function openPicturePathSetup() {
  $("#picturePathReviewer").value = state.picturePath.reviewerRole;
  $("#picturePathRules").value = state.picturePath.ruleSet;
  $("#picturePathSetupDialog").showModal();
}
async function startPicturePath(event) {
  event.preventDefault();
  state.picturePath.reviewerRole = $("#picturePathReviewer").value;
  state.picturePath.ruleSet = $("#picturePathRules").value;
  state.picturePath.setupComplete = true;
  $("#picturePathSetupDialog").close();
  await compileExperience({ quiet: true });
  state.picturePath.childSession = true;
  document.body.classList.add("is-child-session");
  renderExperience();
}
function leaveChildPreview() {
  stopSpeaking();
  state.picturePath.childSession = false;
  state.picturePath.setupComplete = false;
  document.body.classList.remove("is-child-session");
  resetJourney();
  toast("The child preview ended. Nothing was sent or bought.");
}
function activateCurrentView(event) {
  if (state.scenario === "toy" && state.mode === "picturepath" && !state.picturePath.setupComplete) {
    event?.preventDefault?.();
    openPicturePathSetup();
    return;
  }
  return compileExperience(event);
}

async function compileExperience(options = {}) {
  if (!options || options instanceof Event || typeof options !== "object") options = {};
  const button = $("#activateButton");
  const original = button?.innerHTML || "Show clearer view";
  const previousValues = { ...state.values };
  const previousStep = state.currentStep;
  if (button) { button.disabled = true; button.innerHTML = "Preparing demo…"; }
  document.body.classList.add("is-compiling");
  document.body.classList.remove("just-compiled");
  $("#verificationBadge").hidden = true;
  $("#evidenceRibbon").hidden = true;
  postToSite({ type: "human-mode-scan", active: true, mode: state.mode });
  renderCompileStage();
  try {
    const request = api("/api/compile", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, passport: state.passport, prefer_live_ai: false }) });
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
    if (!options.quiet) toast(`${modeLabels[state.mode]} is ready. The task is unchanged.`);
    window.setTimeout(() => document.body.classList.remove("just-compiled"), 1200);
    return experience;
  } catch (error) {
    document.body.classList.remove("is-compiling");
    postToSite({ type: "human-mode-scan", active: false });
    renderEmptyState();
    toast("Human Mode could not make this view. Please try again.");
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
function picturePathChoices(step) {
  if (!state.picturePath.childSession || state.picturePath.ruleSet === "science_space") return step.choices;
  return step.choices.filter(choice => choice.metadata?.category === "science");
}
function productSpeechText(product) {
  const m = product?.metadata || {};
  return `${product?.label || "Toy"}. ${m.description || ""} ${money(m.price)}. Sold by ${m.seller || "the seller"}. ${m.shipping || ""} ${m.sponsored ? "This is an ad." : "This is not an ad."}`;
}
function choiceMarkup(step) {
  const field = stepField(step), current = state.values[field];
  return `<div class="choice-grid" role="radiogroup" aria-label="${escapeHtml(step.title)}">${step.choices.map(choice => `<button type="button" class="choice-card ${current === choice.id ? "is-selected" : ""}" data-choice-id="${escapeHtml(choice.id)}" role="radio" aria-checked="${current === choice.id}"><span class="choice-icon">${escapeHtml(choice.icon || "•")}</span><span><strong>${escapeHtml(choice.label)}</strong>${choice.metadata?.description ? `<small>${escapeHtml(choice.metadata.description)}</small>` : ""}</span></button>`).join("")}</div>`;
}
function productMarkup(step) {
  const current = state.values.selected_product;
  const choices = picturePathChoices(step);
  if (state.picturePath.childSession) {
    return `<div class="product-grid child-product-grid" role="radiogroup" aria-label="Choose a toy">${choices.map(product => `<div class="child-product-choice"><button type="button" class="product-card child-product-card ${current === product.id ? "is-selected" : ""}" data-product-id="${escapeHtml(product.id)}" role="radio" aria-checked="${current === product.id}"><img src="${escapeHtml(product.image)}" alt=""><strong>${escapeHtml(product.label)}</strong></button><button type="button" class="hear-product-button" data-hear-product="${escapeHtml(product.id)}">🔊 Hear it</button></div>`).join("")}</div>`;
  }
  return `<div class="product-grid" role="radiogroup" aria-label="Choose a product">${choices.map(product => { const m = product.metadata || {}; return `<button type="button" class="product-card ${current === product.id ? "is-selected" : ""}" data-product-id="${escapeHtml(product.id)}" role="radio" aria-checked="${current === product.id}"><img src="${escapeHtml(product.image)}" alt=""><strong>${escapeHtml(product.label)}</strong><span class="product-price">${money(m.price)}</span><div class="product-meta">${m.sponsored ? `<span class="meta-pill sponsored">Ad</span>` : `<span class="meta-pill">Not an ad</span>`}<span class="meta-pill">${escapeHtml(m.age || "")}</span></div></button>`; }).join("")}</div>`;
}
function productSummaryMarkup() {
  const product = selectedProduct(); if (!product) return `<div class="help-box">Choose a product first.</div>`;
  if (state.picturePath.childSession) return `<div class="selected-product-summary child-product-summary"><img src="${escapeHtml(product.image)}" alt=""><div><h4>${escapeHtml(product.label)}</h4><button type="button" class="hear-product-button" id="speakProductButton">🔊 Hear it</button></div></div>`;
  const m = product.metadata || {}; return `<div class="selected-product-summary"><img src="${escapeHtml(product.image)}" alt=""><div><h4>${escapeHtml(product.label)}</h4><p>${escapeHtml(m.description || "")}</p><p><strong>${money(m.price)}</strong> · ${escapeHtml(m.seller || "")}</p><p>${escapeHtml(m.shipping || "")}</p><button type="button" class="small-button" id="speakProductButton">🔊 Hear this choice</button></div></div>`;
}
function trustMarkup(step) {
  if (state.scenario === "toy") {
    const product = selectedProduct(), m = product?.metadata || {};
    return `<div class="trust-list"><div class="trust-row"><span>Grown-up's price limit</span><strong>${money(step.metadata?.max_price || 35)}</strong></div><div class="trust-row"><span>Selected product</span><strong>${escapeHtml(product?.label || "Not selected yet")}</strong></div>${product ? `<div class="trust-row"><span>Seller</span><strong>${escapeHtml(m.seller)}</strong></div><div class="trust-row"><span>Ad</span><strong>${m.sponsored ? "Yes" : "No"}</strong></div><div class="trust-row"><span>Repeat payment</span><strong>${m.recurring ? "Yes" : "No"}</strong></div>` : ""}<div class="trust-row blocked-row"><span>Can this page buy it?</span><strong>No</strong></div></div>`;
  }
  return `<div class="trust-list"><div class="trust-row"><span>You must provide</span><strong>Card number, proof, and start date</strong></div><div class="trust-row"><span>You can skip</span><strong>Phone number ${state.values.phone?.trim() ? "— included by choice" : "— left blank"}</strong></div><div class="trust-row"><span>Payment</span><strong>None</strong></div><div class="trust-row"><span>Real task result</span><strong>MetroLink would receive the application</strong></div></div>`;
}
function reviewMarkup() {
  if (state.scenario === "toy") {
    const p = selectedProduct(), m = p?.metadata || {};
    return `<div class="review-list"><div class="review-row"><span>Choice</span><strong>${escapeHtml(p?.label || "Not selected")}</strong></div><div class="review-row"><span>Price and seller</span><strong>${p ? `${money(m.price)} · ${escapeHtml(m.seller)}` : "—"}</strong></div><div class="review-row"><span>Ad</span><strong>${m.sponsored ? "Yes" : "No"}</strong></div><div class="review-row"><span>What will happen</span><strong>Show one choice to a grown-up on this device</strong></div><div class="review-row blocked-row"><span>Can this page buy it?</span><strong>No</strong></div></div>`;
  }
  return `<div class="review-list"><div class="review-row"><span>Card number</span><strong>${escapeHtml(state.values.card_number || "Not entered")}</strong></div><div class="review-row"><span>Reason for reduced fare</span><strong>${escapeHtml(reducedFareReason())}</strong></div><div class="review-row"><span>Letter</span><strong>Approval letter · June 1, 2026</strong></div><div class="review-row"><span>Phone</span><strong>${escapeHtml(state.values.phone?.trim() || "Left blank (optional)")}</strong></div><div class="review-row"><span>What will happen</span><strong>Demo only — nothing will be sent</strong></div></div>`;
}
function documentMarkup(step) {
  return `<div class="document-card"><div class="document-thumb">PDF</div><div><h4>Approval letter</h4><p>The letter says the reduced fare starts June 1, 2026.</p><div class="inline-actions"><button type="button" class="small-button" data-source-index="0">View original</button>${step.metadata?.allow_support && state.passport.support_permissions.allow_single_question_share ? `<button type="button" class="small-button" id="askSupportButton">Preview help</button>` : ""}</div></div></div><div class="step-control"><label for="stepDate">Reduced-fare start date</label><input id="stepDate" type="date" value="${escapeHtml(state.values.eligibility_start_date || step.metadata?.date || "")}"><div class="input-hint">Taken from the letter, not guessed.</div></div>`;
}
function stepControlMarkup(step) {
  const field = stepField(step);
  if (step.input_type === "text") return `<label for="stepInput">${step.metadata?.optional ? "Optional answer" : "Your answer"}</label><input class="text-input" id="stepInput" value="${escapeHtml(state.values[field] || "")}" ${step.required ? "required" : ""} placeholder="${field === "card_number" ? "4820017742" : "Area code and number"}"><div class="input-hint">${step.metadata?.optional ? "Leave empty to omit this information." : "Human Mode checks the format before continuing."}</div>`;
  if (step.input_type === "choice") return `${choiceMarkup(step)}${step.metadata?.document ? `<div class="help-box">Human Mode checks this answer against the letter dated June 1, 2026.</div>` : ""}`;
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
  const sourceLabel = ref?.label || "Original task information";
  $("#evidenceKicker").textContent = `Original page · step ${state.currentStep + 1}`;
  $("#evidenceLabel").textContent = `${sourceLabel} → ${step.title}`;
  $("#evidenceState").textContent = step.risk === "high" ? "Check first" : "Linked";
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
  stopSpeaking();
  const step = currentStep();
  const total = state.experience.steps.length;
  const childSession = state.scenario === "toy" && state.mode === "picturepath" && state.picturePath.childSession;
  const pct = ((state.currentStep + 1) / total) * 100;
  const stepNumber = String(state.currentStep + 1).padStart(2, "0");
  const finalLabel = step.action_id === "action.send_parent_request" ? "Ask your grown-up" : "Preview final review";
  $("#adaptiveContent").innerHTML = `<div class="experience-shell" data-testid="experience-shell" data-mode="${escapeHtml(state.mode)}">
    ${childSession ? `<div class="child-preview-bar"><span><strong>PicturePath concept</strong><small>Still needs testing with children</small></span><button type="button" id="leaveChildPreviewButton">Back to grown-up</button></div>` : ""}
    <div class="experience-top">
      <div class="experience-meta">
        <div class="experience-title"><div class="eyebrow">${escapeHtml(modeLabels[state.mode])}${childSession ? "" : ` · ${escapeHtml(state.experience.scenario_label)}`}</div><h2>${childSession ? "Choose one toy" : escapeHtml(state.experience.goal)}</h2>${childSession ? "" : `<p>The goal and requirements stay the same as the original website.</p>`}</div>
      </div>
      <div class="progress-row"><div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div><span class="progress-label">Step ${state.currentStep + 1} of ${total}</span></div>
    </div>
    <div class="step-area">
      <article class="step-card">
        <div class="step-number" aria-hidden="true">${stepNumber}</div>
        <div class="step-heading"><div class="step-icon" aria-hidden="true">${escapeHtml(step.icon)}</div><div><h3>${escapeHtml(step.title)}</h3><p>${escapeHtml(step.prompt)}</p></div>${step.audio_text ? `<button type="button" class="speak-button" id="speakStepButton" aria-label="Read this step aloud" aria-pressed="false">Read</button>` : ""}</div>
        ${step.help_text ? `<div class="help-box">${escapeHtml(step.help_text)}</div>` : ""}
        <div class="step-control">${stepControlMarkup(step)}</div>
        ${childSession ? "" : sourceStrip(step)}
      </article>
    </div>
    ${childSession ? `<div class="child-safety-rule" role="status">Ask only — this cannot buy.</div>` : `<div class="validation-strip"><span>${state.experience.verification.checks.filter(c => c.passed).length}/${state.experience.verification.checks.length} task checks passed</span><button type="button" id="inspectGraphButton">See how this matches the original ↗</button></div>`}
    <footer class="step-footer"><button type="button" class="secondary-button" id="backStepButton" ${state.currentStep === 0 ? "disabled" : ""}>Back</button><button type="button" class="primary-button" data-testid="next-step" id="nextStepButton">${state.currentStep === total - 1 ? finalLabel : "Continue"}</button></footer>
  </div>`;
  $("#adaptiveContent").scrollTop = 0;
  bindStepEvents(step);
  if (childSession) {
    $("#evidenceRibbon").hidden = true;
  } else {
    updateEvidenceRibbon(step);
    highlightCurrentStep(step);
  }
}
function bindStepEvents(step) {
  $("#speakStepButton")?.addEventListener("click", event => {
    if (state.speech.button === event.currentTarget) stopSpeaking();
    else speak(stepSpeechText(step), { button: event.currentTarget });
  });
  $("#speakProductButton")?.addEventListener("click", event => { const p = selectedProduct(); if (p) speak(productSpeechText(p), { button: event.currentTarget }); });
  $$('[data-hear-product]').forEach(button => button.addEventListener("click", event => {
    const p = currentStep()?.choices?.find(choice => choice.id === button.dataset.hearProduct);
    if (p) speak(productSpeechText(p), { button: event.currentTarget });
  }));
  $$(".choice-card").forEach(button => button.addEventListener("click", () => { state.values[stepField(step)] = button.dataset.choiceId; syncValueToSite(stepField(step), button.dataset.choiceId); renderExperience(); }));
  $$(".product-card").forEach(button => button.addEventListener("click", () => { state.values.selected_product = button.dataset.productId; renderExperience(); postToSite({ type: "human-mode-product", product_id: button.dataset.productId }); }));
  $("#stepInput")?.addEventListener("input", event => { state.values[stepField(step)] = event.target.value; syncValueToSite(stepField(step), event.target.value); });
  $("#stepDate")?.addEventListener("change", event => { state.values.eligibility_start_date = event.target.value; syncValueToSite("eligibility_start_date", event.target.value); });
  $$(".source-button").forEach(button => button.addEventListener("click", () => showSource(step.source_refs[Number(button.dataset.sourceIndex)])));
  $("#askSupportButton")?.addEventListener("click", () => openSupport(step));
  $("#inspectGraphButton")?.addEventListener("click", () => setView("graph"));
  $("#leaveChildPreviewButton")?.addEventListener("click", leaveChildPreview);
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
  if (state.scenario === "toy" && state.mode === "picturepath" && state.picturePath.childSession) { openChildRequest(); return; }
  openGuard(step.action_id);
}

function openSupport(step) {
  state.pendingSupportNode = step.source_node_ids.includes("info.benefit_start_date") ? "info.benefit_start_date" : step.source_node_ids[0];
  $("#supportScopeTitle").textContent = step.title; $("#supportConsent").checked = false; $("#supportDialog").showModal();
}
async function sendSupportShare(event) {
  event.preventDefault();
  if (!$("#supportConsent").checked) {
    toast("Check the box to create this local preview.");
    return;
  }
  try {
    const share = await api("/api/support/share", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, contact: $("#supportContact").value, share_type: "single_question", node_ids: [state.pendingSupportNode], note: $("#supportNote").value, consent_confirmed: $("#supportConsent").checked }) });
    if (!share.accepted) { toast("Human Mode could not create this local preview. Please check the question."); return; }
    state.supporterShares.push(share); $("#supportDialog").close(); toast(`Local ${share.expires_in_minutes}-minute preview created for ${$("#supportContact").value}. No message was delivered.`);
  } catch (error) { toast("Human Mode could not create the local help preview. Please try again."); }
}

function guardPairs() {
  if (state.scenario === "toy") { const p = selectedProduct(), m = p?.metadata || {}; return [["Selected product", p?.label || "—"], ["Total price", p ? money(m.price) : "—"], ["Planned information", "Nothing. Review stays on this device."], ["What this page can do", "Show a demo choice to a grown-up. It cannot buy."]]; }
  return [["Card number", state.values.card_number || "—"], ["Reason for reduced fare", reducedFareReason()], ["Letter date", "June 1, 2026"], ["Phone number", state.values.phone?.trim() || "Left blank"], ["Information the real task would send", "Your answers and approval letter"]];
}
function openGuard(actionId) {
  state.pendingAction = actionId; $("#guardReviewCheck").checked = false; $("#guardAcknowledgeCheck").checked = false;
  $("#guardSummary").innerHTML = `<div class="guard-values">${guardPairs().map(([label, value]) => `<div class="guard-value"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join("")}</div>`;
  $("#guardConsequence").textContent = state.scenario === "toy" ? "A grown-up reviews this choice on the same device. Nothing is sent or bought." : "If this were a real application, MetroLink would receive the application and supporting information.";
  $("#guardDialog").showModal();
}
async function createReceipt(outcome, actionId) {
  const product = selectedProduct();
  const values = state.scenario === "toy"
    ? { chosen_toy: product?.label, price: product?.metadata?.price, seller: product?.metadata?.seller }
    : { card_number: state.values.card_number, reason_for_reduced_fare: reducedFareReason(), approval_letter: "June 1, 2026", phone_number: state.values.phone?.trim() || "Left blank" };
  const disclosures = state.scenario === "toy" ? [] : ["transit card number", "reason for reduced fare", "approval letter", "reduced-fare start date", ...(state.values.phone?.trim() ? ["phone number"] : [])];
  return api("/api/receipt", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, action_id: actionId, outcome, values, disclosures, supporter_shares: state.supporterShares, source_node_ids: currentStep()?.source_node_ids || [] }) });
}
function openChildRequest() {
  const p = selectedProduct();
  if (!p) { state.currentStep = 0; renderExperience(); return; }
  $("#childRequestSummary").innerHTML = `<img src="${escapeHtml(p.image)}" alt=""><strong>${escapeHtml(p.label)}</strong>`;
  $("#childRequestDialog").showModal();
}
async function confirmChildRequest(event) {
  event.preventDefault();
  try {
    const decision = await api("/api/guard", { method: "POST", body: JSON.stringify({ scenario_id: "toy", mode: "picturepath", action_id: "action.send_parent_request", review_complete: true, user_acknowledged: true, supervisor_approved: false }) });
    if (!decision.allowed) { toast(decision.reasons.join(" ")); return; }
    $("#childRequestDialog").close();
    state.picturePath.childSession = false;
    document.body.classList.remove("is-child-session");
    renderExperience();
    showParentReview();
  } catch (error) { toast("The demo could not open the grown-up review. Nothing was sent."); }
}
function cancelChildRequest(event) { event.preventDefault(); $("#childRequestDialog").close(); }
async function confirmGuardAction(event) {
  event.preventDefault();
  try {
    const decision = await api("/api/guard", { method: "POST", body: JSON.stringify({ scenario_id: state.scenario, mode: state.mode, action_id: state.pendingAction, review_complete: $("#guardReviewCheck").checked, user_acknowledged: $("#guardAcknowledgeCheck").checked, supervisor_approved: false }) });
    if (!decision.allowed) { toast(decision.reasons.join(" ")); return; }
    $("#guardDialog").close();
    if (state.scenario === "toy") { showParentReview(); }
    else { state.receipt = await createReceipt("simulated_submitted", "action.submit_application"); showReceipt(); postToSite({ type: "human-mode-submitted" }); }
  } catch (error) { toast("Human Mode could not continue. Please review the information and try again."); }
}
function showParentReview() {
  const p = selectedProduct(), m = p.metadata || {};
  $("#parentSummary").innerHTML = `<div class="parent-product"><img src="${escapeHtml(p.image)}" alt=""><div><h3>${escapeHtml(p.label)}</h3><p><strong>${money(m.price)}</strong> · ${escapeHtml(m.seller)}</p><p>${escapeHtml(m.shipping)}</p><p>${m.sponsored ? "Ad" : "Not an ad"} · ${m.recurring ? "Repeat payment" : "No repeat payment"}</p><p><strong>Reviewer:</strong> ${escapeHtml(state.picturePath.reviewerRole)}</p><p><strong>Rules:</strong> ${state.picturePath.ruleSet === "science" ? "Science toys" : "Science or space toys"} · up to CAD 35</p></div></div>`;
  $("#parentDialog").showModal();
}
async function parentApprove(event) { event.preventDefault(); $("#parentDialog").close(); state.receipt = await createReceipt("parent_approved", "action.send_parent_request"); showReceipt(); postToSite({ type: "human-mode-parent-approved" }); }
function parentDecline(event) { event.preventDefault(); $("#parentDialog").close(); state.picturePath.childSession = true; document.body.classList.add("is-child-session"); state.currentStep = 0; renderExperience(); toast("Choose another toy. Nothing was sent or bought."); }
function receiptResultLabel(receipt) {
  return ({ request_sent: "Demo choice ready for a grown-up", simulated_submitted: "Final demo review completed — nothing sent", parent_approved: "Grown-up approved the demo choice", cancelled: "Cancelled" })[receipt?.outcome] || "Finished";
}
function demoRecordText(receipt = state.receipt) {
  if (!receipt) return "";
  const labels = {
    card_number: "Card number",
    reason_for_reduced_fare: "Reason for reduced fare",
    approval_letter: "Approval letter",
    phone_number: "Phone number",
    chosen_toy: "Chosen toy",
    price: "Price",
    seller: "Seller",
  };
  const lines = [
    "Human Mode demo record",
    `Result: ${receiptResultLabel(receipt)}`,
    `Task: ${state.experience?.scenario_label || (receipt.scenario_id === "toy" ? "Toy choice" : "Transit renewal")}`,
    `View: ${modeLabels[receipt.mode] || receipt.mode}`,
  ];
  Object.entries(receipt.values || {}).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== "") lines.push(`${labels[key] || "Demo answer"}: ${value}`);
  });
  if (receipt.disclosures?.length) lines.push(`Information the real task would send: ${receipt.disclosures.join(", ")}`);
  lines.push("This demo did not contact anyone, send or submit anything, buy anything, make a payment, or share information outside this local session.");
  lines.push(`Demo record code: ${receipt.integrity_sha256}`);
  return lines.join("\n");
}
function showReceipt() {
  const r = state.receipt;
  const demoValues = Object.entries(r.values || {}).filter(([, value]) => value !== null && value !== undefined && value !== "");
  const valueRows = demoValues.map(([key, value]) => `<div class="review-row"><span>${escapeHtml(key.replaceAll("_", " "))}</span><strong>${escapeHtml(String(value))}</strong></div>`).join("");
  const plannedInformation = (r.disclosures || []).map(item => `<li>${escapeHtml(item)}</li>`).join("");
  const resultLabel = receiptResultLabel(r);
  $("#receiptContent").innerHTML = `<div class="receipt-banner"><strong>${escapeHtml(r.statement)}</strong><span>${escapeHtml(new Date(r.created_at).toLocaleString())}</span></div><div class="receipt-section"><h3>Demo information and result</h3><div class="review-list">${valueRows}<div class="review-row"><span>Result</span><strong>${escapeHtml(resultLabel)}</strong></div></div>${plannedInformation ? `<h3>Information the real task would send</h3><ul>${plannedInformation}</ul>` : ""}</div><details class="receipt-section"><summary>Demo record code</summary><div class="integrity">${escapeHtml(r.integrity_sha256)}</div></details>`;
  $("#receiptDialog").showModal();
}

function syncPassportForm() {
  $("#passportLanguage").value = state.passport.language; $("#passportDensity").value = state.passport.instruction_density; $("#passportSteps").value = String(state.passport.steps_visible); $("#passportConfirmation").value = state.passport.confirmation_level; $("#passportAudio").checked = state.passport.audio_support; $("#passportSymbols").checked = state.passport.symbol_support !== "off"; $("#passportShare").checked = state.passport.support_permissions.allow_single_question_share; $("#passportMotion").checked = state.passport.reduced_motion;
}
function savePassport(event) {
  event.preventDefault(); state.passport.language = $("#passportLanguage").value; state.passport.instruction_density = $("#passportDensity").value; state.passport.steps_visible = Number($("#passportSteps").value); state.passport.confirmation_level = $("#passportConfirmation").value; state.passport.audio_support = $("#passportAudio").checked; state.passport.symbol_support = $("#passportSymbols").checked ? "optional" : "off"; state.passport.support_permissions.allow_single_question_share = $("#passportShare").checked; state.passport.reduced_motion = $("#passportMotion").checked; stopSpeaking(); updateNarrationControl(); document.body.classList.toggle("reduce-motion", state.passport.reduced_motion); $("#passportDialog").close(); toast("Your preferences are active for this visit."); if (state.experience) compileExperience({ preserveValues: true, preservePosition: true, quiet: true });
}

async function switchMode(mode) {
  if (!mode || mode === state.mode) return;
  state.mode = mode;
  updateActiveButtons();
  if (state.scenario === "toy" && mode === "picturepath") {
    resetJourney();
    openPicturePathSetup();
    return;
  }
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
  const lanes = { "Goal and answers": [], "Choices and documents": [], "Review": [], "What happens next": [] };
  nodes.forEach(node => { if (["goal", "information"].includes(node.kind)) lanes["Goal and answers"].push(node); else if (["decision", "document", "support"].includes(node.kind)) lanes["Choices and documents"].push(node); else if (["validation", "disclosure"].includes(node.kind)) lanes.Review.push(node); else lanes["What happens next"].push(node); });
  return lanes;
}
function graphKindLabel(kind) {
  return ({ goal: "Goal", information: "Answer", decision: "Choice", document: "Document", support: "Help", validation: "Review", disclosure: "Planned information", action: "Next action" })[kind] || "Task step";
}
function graphRiskLabel(risk) {
  return ({ low: "Normal", medium: "Check first", high: "Important", blocked: "Not allowed" })[risk] || "Normal";
}
async function renderGraph() {
  const canvas = $("#graphCanvas"); if (!canvas) return;
  try {
    const graph = state.experience?.graph || await api(`/api/graph/${state.scenario}`);
    if (!graph.nodes.some(node => node.id === state.selectedGraphNode)) state.selectedGraphNode = graph.nodes[0]?.id || null;
    const lanes = groupGraphNodes(graph.nodes);
    canvas.innerHTML = `<div class="graph-lanes">${Object.entries(lanes).map(([label, nodes]) => `<section class="graph-lane"><h3>${escapeHtml(label)}</h3>${nodes.map(node => `<button type="button" class="graph-node ${state.selectedGraphNode === node.id ? "is-selected" : ""}" data-node-id="${escapeHtml(node.id)}"><strong>${escapeHtml(node.title)}</strong><small><span>${escapeHtml(graphKindLabel(node.kind))}</span><span class="risk-pill risk-${escapeHtml(node.risk)}">${escapeHtml(graphRiskLabel(node.risk))}</span></small></button>`).join("") || `<div class="inspector-empty">No steps</div>`}</section>`).join("")}</div>`;
    $$(".graph-node", canvas).forEach(button => button.addEventListener("click", () => { state.selectedGraphNode = button.dataset.nodeId; renderGraphInspector(graph, state.selectedGraphNode); renderGraph(); }));
    if (state.selectedGraphNode) renderGraphInspector(graph, state.selectedGraphNode);
  } catch (error) { canvas.innerHTML = `<div class="loading-card">Human Mode could not load the task details.</div>`; }
}
function renderGraphInspector(graph, nodeId) {
  const node = graph.nodes.find(item => item.id === nodeId); if (!node) return; state.selectedGraphNode = node.id;
  const dependencyTitles = node.dependencies.map(id => graph.nodes.find(item => item.id === id)?.title || "Related task step");
  $("#graphInspector").innerHTML = `<div class="eyebrow">${escapeHtml(graphKindLabel(node.kind))} · ${node.required ? "you must do this" : "you can skip this"}</div><h2 class="inspector-title">${escapeHtml(node.title)}</h2><p>${escapeHtml(node.description || "")}</p><div class="inspector-section"><h4>What to know</h4><p><strong>${escapeHtml(graphRiskLabel(node.risk))}</strong> · ${node.reversible ? "You can change this later" : "This cannot be undone"}</p>${node.consequence ? `<p>${escapeHtml(node.consequence)}</p>` : ""}</div><div class="inspector-section"><h4>Needed first</h4>${dependencyTitles.length ? `<ul>${dependencyTitles.map(title => `<li>${escapeHtml(title)}</li>`).join("")}</ul>` : `<p>Nothing</p>`}</div><div class="inspector-section"><h4>Information the real task would send</h4>${node.data_disclosed.length ? `<ul>${node.data_disclosed.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : `<p>Nothing</p>`}</div><div class="inspector-section"><h4>Where this came from</h4>${node.source_refs.length ? node.source_refs.map((ref, i) => `<button type="button" class="source-button inspector-source" data-ref-index="${i}">↗ ${escapeHtml(ref.label)}</button>`).join(" ") : `<p>No matching page item.</p>`}</div>`;
  $$(".inspector-source").forEach(button => button.addEventListener("click", () => showSource(node.source_refs[Number(button.dataset.refIndex)])));
}
function plainFieldLabel(field) {
  return ({
    card_number: "Card number",
    eligibility_basis: "Reason for reduced fare",
    eligibility_document: "Approval letter",
    eligibility_start_date: "Reduced-fare start date",
    phone_number: "Phone number",
    category: "Toy kind",
    selected_product: "Chosen toy",
  })[field] || String(field || "Task item").replaceAll("_", " ");
}
function taskGuideMarkup(manifest) {
  const task = manifest?.tasks?.[0] || {};
  const required = (task.required_fields || []).map(item => `<li>${escapeHtml(plainFieldLabel(item))}</li>`).join("");
  const optional = (task.optional_fields || []).map(item => `<li>${escapeHtml(plainFieldLabel(item))}</li>`).join("");
  const next = state.scenario === "toy"
    ? "A grown-up reviews the choice on this device. This demo contacts no one and cannot buy anything."
    : "In the real task, the form would go to MetroLink. This demo sends nothing.";
  return `<div class="task-guide"><section><h3>Goal</h3><p>${escapeHtml(task.goal || "Complete the task")}</p></section><section><h3>You must provide</h3>${required ? `<ul>${required}</ul>` : `<p>Nothing</p>`}</section><section><h3>You can skip</h3>${optional ? `<ul>${optional}</ul>` : `<p>Nothing</p>`}</section><section><h3>What happens next</h3><p>${escapeHtml(next)}</p></section></div>`;
}
async function renderStudio() {
  const content = $("#studioContent"); if (!content) return; content.innerHTML = `<div class="loading-card">Loading the made-up example…</div>`;
  try {
    const data = await api(`/api/studio/${state.scenario}`), a = data.analytics, delta = a.completion_after - a.completion_before;
    content.innerHTML = `<div class="kpi-grid"><div class="kpi-card"><span>Made-up visits</span><strong>${a.sample_sessions}</strong><em>Made-up example</em></div><div class="kpi-card"><span>Finished before</span><strong>${a.completion_before}%</strong><em>Made-up starting point</em></div><div class="kpi-card"><span>Finished with Human Mode</span><strong>${a.completion_after}%</strong><em>Made-up result</em></div><div class="kpi-card"><span>Example change</span><strong>+${delta}</strong><em>Points out of 100</em></div></div><div class="studio-grid"><article class="studio-card"><h2>Where people might get stuck</h2><p>These invented totals show the kind of report a website team could use. No activity was used to make them.</p><div class="friction-list">${a.friction_points.map(item => `<div class="friction-item"><div class="friction-head"><strong>${escapeHtml(item.label)}</strong><span>${item.affected_pct}%</span></div><div class="friction-bar"><span style="width:${item.affected_pct}%"></span></div><p>${escapeHtml(item.recommendation)}</p></div>`).join("")}</div><div class="privacy-note"><strong>No activity was used to make these totals.</strong> This made-up report was not delivered to a real website or outside service.</div></article><article class="studio-card"><h2>Task guide for Human Mode</h2><p>A website team can provide a clear list of the task steps so Human Mode does not have to guess.</p><details><summary>Show the example task guide</summary>${taskGuideMarkup(data.manifest)}</details></article></div>`;
  } catch (error) { content.innerHTML = `<div class="loading-card">Human Mode could not load the made-up example.</div>`; }
}

const demoScenes = [
  {
    duration: 8, kicker: "The problem", title: "Many websites are hard to follow.",
    text: "Long instructions, unfamiliar layouts, and unclear results can make an ordinary task difficult.",
    caption: ["The problem", "Many websites are hard to follow."], focus: ".site-panel",
    action: async () => { if (state.scenario !== "transit") setScenario("transit"); else resetJourney(); setView("journey"); await sleep(180); },
  },
  {
    duration: 8, kicker: "A clearer view", title: "This saved demo shows the task in clearer steps.",
    text: "Human Mode uses saved task steps and keeps the same goal, choices, and result as the sample website.",
    caption: ["A clearer view", "Same task. Clearer steps."], focus: ".adaptive-panel",
    action: async () => { state.mode = "clearstep"; updateActiveButtons(); await compileExperience({ demo: true, quiet: true }); },
  },
  {
    duration: 7, kicker: "Linked to the page", title: "Each step stays linked to the original.",
    text: "ClearStep shows one decision and points to the matching place on the page.",
    caption: ["ClearStep", "One clear decision. One matching page item."], focus: ".step-card",
    action: async () => { state.currentStep = 0; state.values.card_number = "0482917356"; syncValueToSite("card_number", state.values.card_number); renderExperience(); },
  },
  {
    duration: 7, kicker: "Same task", title: "Required and optional information stay different.",
    text: "Human Mode cannot add a question or turn an optional answer into a required one.",
    caption: ["Same task", "The clearer view cannot change what the website asks."], focus: ".evidence-ribbon",
    action: async () => { state.currentStep = 1; state.values.eligibility_basis = "eligibility_letter"; syncValueToSite("eligibility_basis", "eligibility_letter"); renderExperience(); },
  },
  {
    duration: 8, kicker: "Help preview", title: "Preview one question for someone you trust.",
    text: "You choose the question and the person. This local demo does not contact them.",
    caption: ["Local help preview", "One question. No message delivered."], focus: "#supportDialog",
    action: async () => { state.currentStep = 2; renderExperience(); await sleep(250); openSupport(currentStep()); },
  },
  {
    duration: 8, kicker: "You stay in control", title: "Preview what the real task would send.",
    text: "Human Mode shows the planned information and what would happen next. This demo sends nothing.",
    caption: ["Final review preview", "See the plan. Nothing is sent."], focus: "#guardDialog",
    action: async () => { closeAllDialogs(); state.values.phone = ""; state.currentStep = 4; renderExperience(); await sleep(180); openGuard("action.submit_application"); },
  },
  {
    duration: 8, kicker: "Another useful view", title: "Trust shows what the website needs.",
    text: "The same transit task can show required information, optional information, and the result more clearly.",
    caption: ["Trust", "See what is needed and what can be skipped."], focus: ".adaptive-panel",
    action: async () => { closeAllDialogs(); state.mode = "trust"; updateActiveButtons(); setView("journey"); await compileExperience({ demo: true, quiet: true }); },
  },
  {
    duration: 8, kicker: "Required or optional", title: "The phone number stays optional.",
    text: "Trust makes the difference visible without changing what the website asks.",
    caption: ["Same requirements", "Optional stays optional."], focus: ".trust-list",
    action: async () => { state.currentStep = 0; state.values.phone = ""; renderExperience(); },
  },
  {
    duration: 7, kicker: "Planned result", title: "See who would receive the information.",
    text: "The saved task says what MetroLink would receive. This demo stops at the preview.",
    caption: ["What happens next", "Review the plan before you finish the demo."], focus: ".trust-list",
    action: async () => { state.currentStep = 1; renderExperience(); },
  },
  {
    duration: 7, kicker: "Task details", title: "Each step shows where it came from.",
    text: "You can inspect what comes first, what information the real task plans to send, and what would happen next.",
    caption: ["Task details", "Every step links back to the original."], focus: ".graph-layout",
    action: async () => { closeAllDialogs(); state.selectedGraphNode = "action.submit_application"; setView("graph"); await renderGraph(); },
  },
  {
    duration: 7, kicker: "Made-up website report", title: "Made-up group totals can show unclear steps.",
    text: "No activity was collected to create these invented totals, and nothing was sent.",
    caption: ["Made-up example", "See the kind of report a website team could use."], focus: ".studio-grid",
    action: async () => { setView("studio"); await renderStudio(); },
  },
  {
    duration: 7, kicker: "The idea", title: "Websites can adapt to the person using them.",
    text: "Human Mode keeps the task while changing how the steps are shown.",
    caption: ["Human Mode", "Same task. A view that works better for you."], focus: ".platform-hero",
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
function updateNarrationControl() {
  const button = $("#directorMute");
  if (!button) return;
  const available = speechAvailable();
  button.disabled = !available;
  button.textContent = available && !state.demo.muted ? "🔊" : "🔇";
  button.setAttribute("aria-pressed", String(state.demo.muted));
  button.setAttribute("aria-label", available ? (state.demo.muted ? "Turn on narration" : "Mute narration") : "Narration unavailable; captions remain visible");
}
function tryDemoAdvance(sceneToken) {
  if (!state.demo.active || state.demo.paused || sceneToken !== state.demo.sceneToken) return;
  if (!state.demo.minimumElapsed || !state.demo.narrationDone) return;
  if (state.demo.index >= demoScenes.length - 1) stopDemo(true);
  else runDemoScene(state.demo.index + 1);
}
function markDemoNarrationDone(sceneToken) {
  if (!state.demo.active || sceneToken !== state.demo.sceneToken) return;
  state.demo.narrationDone = true;
  tryDemoAdvance(sceneToken);
}
function speakDemoScene(scene, sceneToken = state.demo.sceneToken) {
  if (!state.demo.active || state.demo.paused) return;
  if (state.demo.muted || !speechAvailable()) { markDemoNarrationDone(sceneToken); return; }
  state.demo.narrationDone = false;
  const started = speak(`${scene.title} ${scene.text}`, {
    silentUnavailable: true,
    onComplete: () => markDemoNarrationDone(sceneToken),
  });
  if (!started) markDemoNarrationDone(sceneToken);
}
function toggleDemoMute() {
  if (!speechAvailable()) return;
  state.demo.muted = !state.demo.muted;
  if (state.demo.muted) {
    stopSpeaking();
    markDemoNarrationDone(state.demo.sceneToken);
  }
  updateNarrationControl();
  if (!state.demo.muted && state.demo.active && !state.demo.paused) speakDemoScene(demoScenes[state.demo.index]);
}
function scheduleDemoAdvance(sceneToken = state.demo.sceneToken) {
  window.clearTimeout(state.demo.timer);
  if (!state.demo.active || state.demo.paused) return;
  const scene = demoScenes[state.demo.index];
  state.demo.timer = window.setTimeout(() => {
    if (!state.demo.active || sceneToken !== state.demo.sceneToken) return;
    state.demo.minimumElapsed = true;
    tryDemoAdvance(sceneToken);
  }, scene.duration * 1000 * state.demo.speed);
}
async function runDemoScene(index) {
  if (!state.demo.active) return;
  window.clearTimeout(state.demo.timer);
  stopSpeaking();
  state.demo.index = Math.max(0, Math.min(index, demoScenes.length - 1));
  state.demo.sceneToken += 1;
  const sceneToken = state.demo.sceneToken;
  state.demo.minimumElapsed = false;
  state.demo.narrationDone = state.demo.muted || !speechAvailable();
  closeAllDialogs();
  clearDemoFocus();
  const scene = demoScenes[state.demo.index];
  updateDirector(scene, state.demo.index);
  try {
    await scene.action();
    await sleep(state.passport.reduced_motion ? 10 : 120);
    if (!state.demo.active || sceneToken !== state.demo.sceneToken) return;
    focusDemoTarget(scene.focus);
    speakDemoScene(scene, sceneToken);
  } catch (error) {
    toast(`Demo scene failed: ${error.message}`);
    stopDemo(true);
    return;
  }
  scheduleDemoAdvance(sceneToken);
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
  updateNarrationControl();
  runDemoScene(0);
}
function stopDemo(keepScene = true) {
  window.clearTimeout(state.demo.timer);
  state.demo.sceneToken += 1;
  stopSpeaking();
  state.demo.active = false;
  state.demo.paused = false;
  state.demo.minimumElapsed = false;
  state.demo.narrationDone = false;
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
  if (state.demo.paused) { window.clearTimeout(state.demo.timer); stopSpeaking(); }
  else {
    state.demo.minimumElapsed = false;
    state.demo.narrationDone = state.demo.muted || !speechAvailable();
    speakDemoScene(demoScenes[state.demo.index]);
    scheduleDemoAdvance();
  }
}
function nextDemoScene() { if (state.demo.active) runDemoScene(Math.min(demoScenes.length - 1, state.demo.index + 1)); }
function previousDemoScene() { if (state.demo.active) runDemoScene(Math.max(0, state.demo.index - 1)); }

async function initCapabilities() {
  try {
    await api("/api/health"); $("#serverStatus").textContent = "Demo ready"; $("#serverDot").classList.add("is-ok"); state.capabilities = await api("/api/capabilities");
  } catch (error) { $("#serverStatus").textContent = "Demo unavailable"; toast("The local demo could not connect. Please try again."); }
}
function bindGlobalEvents() {
  $$(".scenario-button").forEach(button => button.addEventListener("click", () => setScenario(button.dataset.scenario)));
  $$(".nav-button").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
  $$(".mode-button").forEach(button => button.addEventListener("click", () => switchMode(button.dataset.mode)));
  $("#activateButton").addEventListener("click", activateCurrentView); $("#showcaseButton").addEventListener("click", startDemo); $("#passportButton").addEventListener("click", () => { syncPassportForm(); $("#passportDialog").showModal(); }); $("#extensionSetupButton").addEventListener("click", () => $("#extensionSetupDialog").showModal()); $("#savePassportButton").addEventListener("click", savePassport); $("#sendSupportButton").addEventListener("click", sendSupportShare); $("#confirmActionButton").addEventListener("click", confirmGuardAction); $("#startPicturePathButton").addEventListener("click", startPicturePath); $("#childRequestConfirmButton").addEventListener("click", confirmChildRequest); $("#childRequestBackButton").addEventListener("click", cancelChildRequest); $("#parentApproveButton").addEventListener("click", parentApprove); $("#parentDeclineButton").addEventListener("click", parentDecline);
  $("#copyReceiptButton").addEventListener("click", async event => { event.preventDefault(); if (!state.receipt) return; try { await navigator.clipboard.writeText(demoRecordText()); toast("Demo record copied."); } catch (_) { toast("Clipboard access is unavailable."); } });
  $("#directorMute").addEventListener("click", toggleDemoMute); $("#directorPause").addEventListener("click", toggleDemoPause); $("#directorNext").addEventListener("click", nextDemoScene); $("#directorPrevious").addEventListener("click", previousDemoScene); $("#directorClose").addEventListener("click", () => stopDemo(true));
  window.addEventListener("keydown", event => { if (!state.demo.active) return; if (event.key === "Escape") stopDemo(true); if (event.key === " ") { event.preventDefault(); toggleDemoPause(); } });
  window.addEventListener("message", event => { if (event.origin !== window.location.origin) return; if (event.data?.type === "demo-ready") postToSite({ type: "human-mode-state", active: Boolean(state.experience), mode: state.mode }); });
}
async function init() {
  bindGlobalEvents(); syncPassportForm(); updateActiveButtons(); updateNarrationControl(); renderEmptyState(); await initCapabilities();
  window.HumanModeDemo = { start: startDemo, stop: stopDemo, next: nextDemoScene, previous: previousDemoScene, recordText: demoRecordText, scenes: demoScenes.length, duration: demoTotalDuration };
  window.HumanModeSpeech = {
    chunks: speechChunks, fullStepText: stepSpeechText, stop: stopSpeaking,
    speak, chooseVoice: chooseSpeechVoice, normalizeLocale: normalizeSpeechLocale,
  };
  if (new URLSearchParams(window.location.search).get("autoplay") === "1") window.setTimeout(startDemo, 450);
}
init();
