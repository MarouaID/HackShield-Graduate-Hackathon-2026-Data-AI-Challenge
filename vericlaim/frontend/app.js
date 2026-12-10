const $ = (selector) => document.querySelector(selector);
const state = { cases: [], current: null, source: "all", query: "" };

const routeNames = {
  automatic: "Décision automatique attendue",
  human_review: "Revue humaine attendue",
  fraud_review: "Revue fraude attendue",
};
const decisionNames = { covered: "Couvert", undetermined: "Indéterminé", not_covered: "Non couvert" };
const riskNames = { low: "Risque faible attendu", high: "Risque élevé attendu", unknown: "Risque inconnu attendu" };
const sourceNames = { form: "Formulaire", pdf: "Document", image: "Image", audio: "Audio", contract: "Contrat" };
const sourceIcons = { form: "F", pdf: "D", image: "I", audio: "A", contract: "C" };

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function euro(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(value);
}

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => element.classList.remove("show"), 2400);
}

async function requestJSON(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `Erreur ${response.status}`);
  return body;
}

async function loadCases(selectedId) {
  const result = await requestJSON("/api/cases");
  state.cases = result.cases || [];
  $("#nav-count").textContent = String(state.cases.length);
  renderCaseList();
  const id = selectedId || state.current?.claim_id || state.cases[0]?.claim_id;
  if (id) await selectCase(id);
}

function renderCaseList() {
  const list = $("#case-list");
  list.innerHTML = state.cases.map((item) => `
    <button class="queue-case ${state.current?.claim_id === item.claim_id ? "selected" : ""}" data-case="${escapeHTML(item.claim_id)}">
      <span class="queue-case-mark">${escapeHTML((item.incident_type || "AU").slice(0, 2).toUpperCase())}</span>
      <span><strong>${escapeHTML(item.claim_id)}</strong><small>${escapeHTML(item.incident_type)} · ${escapeHTML(item.incident_date)}</small></span>
    </button>`).join("");
  list.querySelectorAll("[data-case]").forEach((button) => button.addEventListener("click", () => selectCase(button.dataset.case)));
}

async function selectCase(claimId) {
  try {
    const payload = await requestJSON(`/api/cases/${encodeURIComponent(claimId)}`);
    state.current = payload;
    state.source = "all";
    state.query = "";
    $("#evidence-search").value = "";
    renderCaseList();
    renderCase(payload);
    $("#audit-result").classList.add("hidden");
  } catch (error) {
    toast(`Impossible de charger le dossier : ${error.message}`);
  }
}

function renderCase(data) {
  const incident = data.incident || {};
  const policy = data.policy || {};
  const evidences = data.evidence_store?.evidences || [];
  const validation = data.validation || {};
  const expected = data.benchmark_reference || {};
  const valid = validation.status === "validated" || validation.status === "validated_with_warnings";

  $("#case-id").textContent = data.claim_id;
  $("#case-status").textContent = valid ? "Entrées validées" : "À vérifier";
  $("#case-status").classList.toggle("invalid", !valid);
  $("#case-title").textContent = titleCase(incident.type || "Sinistre automobile");
  $("#case-description").textContent = incident.description || "Aucune description fournie.";
  $("#headline-amount").textContent = euro(data.estimated_amount_eur);
  $("#incident-date").textContent = `Date du sinistre : ${incident.date || "non renseignée"}`;
  $("#stat-claim").textContent = data.claim_id;
  $("#stat-date").textContent = `Sinistre du ${incident.date || "—"}`;
  $("#stat-validation").textContent = valid ? "Validé" : "À vérifier";
  $("#stat-attachment-count").textContent = `${(data.attachments || []).filter((item) => item.status === "present").length} / ${(data.attachments || []).length} pièces présentes`;
  $("#stat-evidence").textContent = String(evidences.length);
  $("#stat-amount").textContent = euro(data.estimated_amount_eur);
  $("#decision-message").textContent = data.decision_engine?.message || "Aucun moteur de décision connecté.";

  const route = routeNames[expected.route] || expected.route || "—";
  $("#reference-route").textContent = route;
  $("#reference-risk").textContent = riskNames[expected.fraud_risk] || "Risque —";
  $("#policy-id").textContent = policy.policy_id || "Police non trouvée";
  $("#policy-details").innerHTML = `
    <div class="policy-field"><small>PRODUIT</small><strong>${escapeHTML(policy.product || "—")}</strong></div>
    <div class="policy-field"><small>FRANCHISE</small><strong>${euro(policy.deductible_eur)}</strong></div>
    <div class="policy-field"><small>DÉBUT</small><strong>${escapeHTML(policy.effective_from || "—")}</strong></div>
    <div class="policy-field"><small>FIN</small><strong>${escapeHTML(policy.effective_to || "—")}</strong></div>`;
  $("#reference-citations").innerHTML = (expected.required_citations || []).map((id) => `<span class="citation-tag">${escapeHTML(id)}</span>`).join("") || "<span class=\"step-status\">Aucune référence</span>";

  const present = (data.attachments || []).filter((item) => item.status === "present").length;
  const missing = (data.attachments || []).filter((item) => item.status !== "present").length;
  const coverage = (policy.coverage || []).join(", ") || "non renseignée";
  $("#case-meta").innerHTML = `
    <span class="meta-pill"><b>Police</b> ${escapeHTML(policy.policy_id || "—")}</span>
    <span class="meta-pill"><b>Pièces</b> ${present} présente(s)${missing ? ` · ${missing} à vérifier` : ""}</span>
    <span class="meta-pill"><b>Garantie(s)</b> ${escapeHTML(coverage)}</span>
    ${validation.warnings?.length ? `<span class="meta-pill"><b>Attention</b> ${validation.warnings.length} avertissement(s)</span>` : ""}
    ${validation.errors?.length ? `<span class="meta-pill"><b>Erreurs</b> ${validation.errors.length}</span>` : ""}`;

  renderPipeline(data);
  renderAttachments(data);
  renderSourceChips(evidences);
  renderEvidence(evidences);
}

function titleCase(text) {
  return String(text).replaceAll("_", " ").replace(/\b\p{L}/gu, (letter) => letter.toUpperCase());
}

function renderPipeline(data) {
  const valid = data.validation?.status === "validated" || data.validation?.status === "validated_with_warnings";
  const steps = [
    { name: "Réception et validation", state: valid ? "done" : "current", status: valid ? "Terminé" : "À vérifier" },
    { name: "Extraction formulaire / devis", state: data.evidence_store?.evidences?.length ? "done" : "current", status: data.evidence_store?.evidences?.length ? "Terminé" : "En cours" },
    { name: "Recherche des clauses (RAG)", state: "waiting", status: "À connecter" },
    { name: "Fraude et cohérence", state: "waiting", status: "À connecter" },
    { name: "Arbitrage et lettre", state: "waiting", status: "À connecter" },
  ];
  $("#pipeline-list").innerHTML = steps.map((step, index) => `
    <div class="pipeline-step"><span class="step-dot ${step.state}">${step.state === "done" ? "✓" : index + 1}</span><span class="step-name">${step.name}</span><span class="step-status ${step.state === "done" ? "done" : ""}">${step.status}</span></div>`).join("");
  const completed = steps.filter((step) => step.state === "done").length;
  document.querySelector(".pipeline-count").textContent = `${String(completed).padStart(2, "0")} / 05`;
}

function renderAttachments(data) {
  const attachments = data.attachments || [];
  const imageStatus = data.image_analysis?.status;
  $("#attachment-summary").textContent = `${attachments.length} pièce(s)`;
  $("#attachment-list").innerHTML = attachments.map((item) => {
    const isImage = item.type === "image";
    let stateLabel = item.status === "present" ? "Présente" : item.status === "missing" ? "Manquante" : "À vérifier";
    let detail = sourceNames[item.type] || item.type || "Fichier";
    let stateClass = item.status === "present" ? "attachment-ok" : "attachment-error";
    if (isImage && imageStatus === "unsupported_image_format") {
      stateLabel = "Non analysée";
      detail = "Illustration SVG · aucun modèle photo appliqué";
      stateClass = "attachment-review";
    } else if (isImage && imageStatus === "model_unavailable") {
      stateLabel = "Modèle absent";
      detail = "Photo en attente du checkpoint local";
      stateClass = "attachment-review";
    } else if (isImage && imageStatus === "extracted") {
      detail = "Image traitée par le modèle local";
    }
    return `<div class="attachment-row"><span class="attachment-kind ${isImage ? "image" : item.type === "pdf" ? "document" : "form"}">${escapeHTML(sourceIcons[item.type] || "F")}</span><span class="attachment-info"><strong>${escapeHTML(item.name)}</strong><small>${escapeHTML(detail)}${item.error ? ` · ${escapeHTML(item.error)}` : ""}</small></span><span class="attachment-status ${stateClass}">${escapeHTML(stateLabel)}</span></div>`;
  }).join("") || `<div class="empty-state">Aucune pièce jointe dans ce dossier.</div>`;
}

function renderSourceChips(evidences) {
  const available = [...new Set(evidences.map((item) => item.source_type))];
  const chips = [{ id: "all", label: "Toutes" }, ...available.map((source) => ({ id: source, label: sourceNames[source] || source }))];
  $("#source-chips").innerHTML = chips.map((chip) => `<button class="source-chip ${state.source === chip.id ? "active" : ""}" data-source="${escapeHTML(chip.id)}">${escapeHTML(chip.label)}</button>`).join("");
  $("#source-chips").querySelectorAll("[data-source]").forEach((button) => button.addEventListener("click", () => {
    state.source = button.dataset.source;
    renderSourceChips(state.current?.evidence_store?.evidences || []);
    renderEvidence(state.current?.evidence_store?.evidences || []);
  }));
}

function renderEvidence(allEvidence) {
  const evidence = allEvidence.filter((item) => {
    const sourceMatches = state.source === "all" || item.source_type === state.source;
    const text = `${item.evidence_id} ${item.claim} ${item.source_ref}`.toLowerCase();
    return sourceMatches && text.includes(state.query.toLowerCase());
  });
  $("#evidence-empty").classList.toggle("hidden", evidence.length > 0);
  $("#evidence-list").innerHTML = evidence.map((item) => {
    const kind = item.source_type || "other";
    return `<article class="evidence-item">
      <span class="evidence-type-icon type-${escapeHTML(kind)}">${escapeHTML(sourceIcons[kind] || "•")}</span>
      <div><div class="evidence-topline"><span class="evidence-id">${escapeHTML(item.evidence_id)}</span><span class="confidence">Confiance ${Math.round(Number(item.confidence || 0) * 100)}%</span></div>
      <p class="evidence-claim">${escapeHTML(item.claim)}</p>
      <div class="evidence-source"><span class="source-label">${escapeHTML(sourceNames[kind] || kind)}</span><span>·</span><span>${escapeHTML(item.source_ref || "Source non précisée")}</span></div></div>
    </article>`;
  }).join("");
}

function openJSON() {
  if (!state.current) return;
  const data = state.current.evidence_store || {};
  $("#json-output").textContent = JSON.stringify(data, null, 2);
  $("#json-modal").classList.remove("hidden");
}
function closeJSON() { $("#json-modal").classList.add("hidden"); }

function auditTraceability() {
  const data = state.current;
  const store = data?.evidence_store;
  const evidence = store?.evidences || [];
  const ids = evidence.map((item) => item.evidence_id);
  const duplicates = ids.filter((id, index) => ids.indexOf(id) !== index);
  const malformed = evidence.filter((item) => !/^ev-[a-z0-9-]+$/.test(item.evidence_id || "") || !item.source_ref || typeof item.claim !== "string" || item.confidence < 0 || item.confidence > 1);
  const knownClauses = new Set(data?.contract_clause_ids || []);
  const absentClauses = (data?.benchmark_reference?.required_citations || []).filter((id) => !knownClauses.has(id));
  const pass = !!store && evidence.length > 0 && duplicates.length === 0 && malformed.length === 0 && absentClauses.length === 0;
  const panel = $("#audit-result");
  panel.classList.remove("hidden");
  panel.classList.toggle("warning", !pass);
  panel.textContent = pass
    ? `Contrôle structurel réussi : ${evidence.length} preuve(s) avec identifiants, sources et confiances valides; clauses de référence présentes dans le contrat. Ce contrôle ne vérifie pas le soutien sémantique des preuves.`
    : `Contrôle à revoir : ${duplicates.length} identifiant(s) en double, ${malformed.length} preuve(s) mal formée(s), ${absentClauses.length} clause(s) de référence absente(s).`;
}

document.addEventListener("DOMContentLoaded", async () => {
  try { await loadCases(); }
  catch (error) { toast(`Serveur indisponible : ${error.message}`); }

  $("#refresh-btn").addEventListener("click", () => loadCases(state.current?.claim_id).then(() => toast("Dossier actualisé")));
  $("#evidence-search").addEventListener("input", (event) => {
    state.query = event.target.value;
    renderEvidence(state.current?.evidence_store?.evidences || []);
  });
  $("#source-filter").addEventListener("click", () => {
    const sources = ["all", ...new Set((state.current?.evidence_store?.evidences || []).map((item) => item.source_type))];
    const index = sources.indexOf(state.source);
    state.source = sources[(index + 1) % sources.length];
    $("#source-filter").innerHTML = `${state.source === "all" ? "Toutes les sources" : escapeHTML(sourceNames[state.source] || state.source)} <span>⌄</span>`;
    renderSourceChips(state.current?.evidence_store?.evidences || []);
    renderEvidence(state.current?.evidence_store?.evidences || []);
  });
  $("#json-open").addEventListener("click", openJSON);
  $("#modal-close").addEventListener("click", closeJSON);
  $("#modal-done").addEventListener("click", closeJSON);
  $("#json-modal").addEventListener("click", (event) => { if (event.target.id === "json-modal") closeJSON(); });
  $("#copy-json").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("#json-output").textContent); toast("EvidenceStore copié"); }
    catch { toast("Copie indisponible dans ce navigateur"); }
  });
  $("#audit-btn").addEventListener("click", auditTraceability);
  document.querySelectorAll(".nav-item").forEach((button) => button.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    if (button.dataset.view === "claims") $("#case-list").scrollIntoView({ behavior: "smooth", block: "center" });
    if (button.dataset.view === "traceability") $("#evidence-panel").scrollIntoView({ behavior: "smooth", block: "start" });
    if (button.dataset.view === "dashboard") window.scrollTo({ top: 0, behavior: "smooth" });
  }));
});
