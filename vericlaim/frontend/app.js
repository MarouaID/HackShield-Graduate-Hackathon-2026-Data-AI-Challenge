const $ = (selector) => document.querySelector(selector);
const state = { cases: [], current: null, query: "" };

const routeLabels = {
  automatic: "Décision automatique",
  human_review: "Revue humaine",
  fraud_review: "Revue fraude",
};
const riskLabels = { low: "Faible", high: "Élevé", unknown: "À déterminer" };
const sourceLabels = { form: "Formulaire", pdf: "Devis / document", image: "Photo", audio: "Audio", contract: "Contrat" };

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function formatEuro(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(value);
}

function showToast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => element.classList.remove("show"), 2600);
}

async function getJSON(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Erreur ${response.status}`);
  return result;
}

async function initialize() {
  try {
    const { cases } = await getJSON("/api/cases");
    state.cases = cases || [];
    $("#case-select").innerHTML = state.cases.map((item) =>
      `<option value="${escapeHTML(item.claim_id)}">${escapeHTML(item.claim_id)} · ${escapeHTML(item.incident_type)}</option>`
    ).join("");
    const initial = new URLSearchParams(location.search).get("case") || state.cases[0]?.claim_id;
    if (initial) await loadClaim(initial);
  } catch (error) {
    showToast(`Le serveur local ne répond pas : ${error.message}`);
  }
}

async function loadClaim(claimId) {
  try {
    const data = await getJSON(`/api/cases/${encodeURIComponent(claimId)}`);
    state.current = data;
    state.query = "";
    $("#evidence-search").value = "";
    $("#case-select").value = claimId;
    renderClaim(data);
    renderJury(data);
  } catch (error) {
    showToast(`Impossible de charger le dossier : ${error.message}`);
  }
}

function renderClaim(data) {
  const incident = data.incident || {};
  const policy = data.policy || {};
  const attachments = data.attachments || [];
  const validation = data.validation || {};
  const valid = ["validated", "validated_with_warnings"].includes(validation.status);
  const stepsDone = valid ? 2 : 0;

  $("#claim-id").textContent = `N° ${data.claim_id}`;
  $("#claim-heading").textContent = valid ? "Nous avons bien reçu votre déclaration" : "Nous vérifions les informations du dossier";
  $("#claim-description").textContent = incident.description || "Aucune description n’a été fournie.";
  $("#incident-date").textContent = incident.date || "—";
  $("#incident-type").textContent = titleCase(incident.type || "—");
  $("#policy-number").textContent = policy.policy_id || "—";
  $("#amount").textContent = formatEuro(data.estimated_amount_eur);
  $("#deductible").textContent = `Franchise prévue : ${formatEuro(policy.deductible_eur)}`;
  $("#validation-status").textContent = valid ? "Informations reçues" : "Informations à vérifier";
  const estimateMissing = (data.evidence_store?.evidences || []).some((item) => item.attributes?.repair_estimate_attached === false);
  const documentTotal = attachments.length + (estimateMissing ? 1 : 0);
  $("#document-count").textContent = `${documentTotal} pièce${documentTotal === 1 ? "" : "s"}`;
  $("#policy-product").textContent = `${policy.product || "Contrat automobile"} · ${policy.policy_id || ""}`;
  $("#coverage-list").textContent = Array.isArray(policy.coverage) ? policy.coverage.join(", ") : policy.coverage || "—";
  $("#progress-count").textContent = `${stepsDone} étape${stepsDone > 1 ? "s" : ""} sur 4`;
  $("#progress-track").innerHTML = `
    <span class="progress-fill" style="width:${stepsDone === 2 ? "31%" : "0%"}"></span>
    ${[
      { name: "Déclaration reçue", note: valid ? "Terminée" : "À vérifier", status: valid ? "done" : "current" },
      { name: "Pièces vérifiées", note: valid ? "Terminée" : "En attente", status: valid ? "done" : "pending" },
      { name: "Analyse du dossier", note: "À venir", status: "pending" },
      { name: "Décision", note: "À venir", status: "pending" },
    ].map((step, index) => `<div class="progress-step ${step.status}"><span class="progress-node">${step.status === "done" ? "✓" : index + 1}</span><strong>${step.name}</strong><small>${step.note}</small></div>`).join("")}`;

  const received = attachments.filter((item) => item.status === "present").length;
  $("#next-step-title").textContent = valid ? "Analyse du dossier" : "Vérification des pièces";
  $("#next-step-copy").textContent = valid
    ? `${received} pièce(s) sont disponibles. Le moteur de décision n’est pas encore connecté dans ce prototype.`
    : `${validation.errors?.length || 1} élément(s) nécessitent une vérification avant la suite du traitement.`;
  renderDocuments(data);
}

function renderDocuments(data) {
  const items = data.attachments || [];
  const imageStatus = data.image_analysis?.status;
  const estimateMissing = (data.evidence_store?.evidences || []).some((item) => item.attributes?.repair_estimate_attached === false);
  const displayedItems = estimateMissing
    ? [...items, { name: "Devis de réparation", type: "pdf", status: "missing", error: "Aucun devis n’est joint au dossier" }]
    : items;
  $("#document-list").innerHTML = displayedItems.map((item) => {
    const isImage = item.type === "image";
    const isDocument = item.type === "pdf";
    let detail = sourceLabels[item.type] || item.type || "Pièce jointe";
    let label = item.status === "present" ? "Reçue" : item.status === "missing" ? "À fournir" : "À vérifier";
    let warning = item.status !== "present";
    if (isImage && imageStatus === "unsupported_image_format") {
      detail = "Visuel de démonstration · non analysé par un modèle photo";
      label = "À analyser";
      warning = true;
    } else if (isImage && imageStatus === "model_unavailable") {
      detail = "En attente du modèle photo local";
      label = "À analyser";
      warning = true;
    } else if (isDocument && item.name.toLowerCase().endsWith(".txt")) {
      detail = "Devis de démonstration · document texte";
    }
    return `<div class="document-row">
      <span class="file-icon ${isImage ? "image" : isDocument ? "document" : "form"}">${isImage ? "IMG" : isDocument ? "PDF" : "DOC"}</span>
      <span class="file-copy"><strong>${escapeHTML(item.name)}</strong><small>${escapeHTML(detail)}${item.error ? ` · ${escapeHTML(item.error)}` : ""}</small></span>
      <span class="file-status ${warning ? "warning" : ""}">${label}</span>
    </div>`;
  }).join("") || `<div class="document-row"><span class="file-copy"><strong>Aucune pièce jointe</strong><small>Le dossier ne contient pas de document.</small></span></div>`;
}

function titleCase(value) {
  return String(value).replaceAll("_", " ").replace(/\b\p{L}/gu, (letter) => letter.toUpperCase());
}

function renderJury(data) {
  const reference = data.benchmark_reference || {};
  const evidence = data.evidence_store?.evidences || [];
  $("#engine-status").textContent = data.decision_engine?.status === "not_integrated" ? "Étape A seulement" : "Disponible";
  $("#expected-route").textContent = routeLabels[reference.route] || reference.route || "—";
  $("#expected-risk").textContent = riskLabels[reference.fraud_risk] || reference.fraud_risk || "—";
  $("#latency").textContent = `${data.latency_ms ?? "—"} ms`;
  $("#clause-tags").innerHTML = (reference.required_citations || []).map((id) => `<span class="clause-tag">${escapeHTML(id)}</span>`).join("") || "Aucune clause de référence";
  renderEvidence(evidence);
  $("#audit-result").classList.add("hidden");
}

function renderEvidence(allEvidence) {
  const results = allEvidence.filter((item) => `${item.evidence_id} ${item.claim} ${item.source_ref}`.toLowerCase().includes(state.query.toLowerCase()));
  $("#evidence-empty").classList.toggle("hidden", results.length > 0);
  $("#evidence-list").innerHTML = results.map((item) => `
    <article class="jury-evidence"><strong>${escapeHTML(item.evidence_id)}</strong><span class="confidence">${Math.round(Number(item.confidence || 0) * 100)} %</span>
      <p>${escapeHTML(item.claim)}</p><small>${escapeHTML(sourceLabels[item.source_type] || item.source_type)} · ${escapeHTML(item.source_ref || "Source non précisée")}</small></article>`).join("");
}

function runTraceabilityCheck() {
  const data = state.current;
  const evidence = data?.evidence_store?.evidences || [];
  const ids = evidence.map((item) => item.evidence_id);
  const duplicates = ids.filter((id, index) => ids.indexOf(id) !== index);
  const malformed = evidence.filter((item) => !/^ev-[a-z0-9-]+$/.test(item.evidence_id || "") || !item.source_ref || typeof item.claim !== "string" || item.confidence < 0 || item.confidence > 1);
  const knownClauses = new Set(data?.contract_clause_ids || []);
  const absentClauses = (data?.benchmark_reference?.required_citations || []).filter((id) => !knownClauses.has(id));
  const ok = evidence.length > 0 && !duplicates.length && !malformed.length && !absentClauses.length;
  const box = $("#audit-result");
  box.classList.remove("hidden");
  box.classList.toggle("warning", !ok);
  box.textContent = ok
    ? `${evidence.length} preuve(s) bien formées, sources et identifiants présents; clauses de référence retrouvées dans le contrat. La vérification sémantique reste humaine.`
    : `${duplicates.length} doublon(s), ${malformed.length} preuve(s) mal formée(s), ${absentClauses.length} clause(s) de référence absente(s).`;
}

function openEvidenceJSON() {
  if (!state.current) return;
  $("#json-output").textContent = JSON.stringify(state.current.evidence_store || {}, null, 2);
  $("#json-modal").classList.remove("hidden");
}

function closeEvidenceJSON() { $("#json-modal").classList.add("hidden"); }

document.addEventListener("DOMContentLoaded", () => {
  initialize();
  $("#case-select").addEventListener("change", (event) => loadClaim(event.target.value));
  $("#jury-toggle").addEventListener("click", () => {
    $("#jury-panel").classList.remove("hidden");
    $("#jury-panel").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  $("#jury-close").addEventListener("click", () => {
    $("#jury-panel").classList.add("hidden");
    $("#jury-toggle").focus();
  });
  $("#evidence-search").addEventListener("input", (event) => {
    state.query = event.target.value;
    renderEvidence(state.current?.evidence_store?.evidences || []);
  });
  $("#audit-button").addEventListener("click", runTraceabilityCheck);
  $("#json-open").addEventListener("click", openEvidenceJSON);
  $("#modal-close").addEventListener("click", closeEvidenceJSON);
  $("#modal-done").addEventListener("click", closeEvidenceJSON);
  $("#json-modal").addEventListener("click", (event) => { if (event.target.id === "json-modal") closeEvidenceJSON(); });
  $("#copy-json").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("#json-output").textContent); showToast("Preuves copiées"); }
    catch { showToast("Copie indisponible dans ce navigateur"); }
  });
  $("#help-button").addEventListener("click", () => showToast("L’assistance est simulée dans cette démonstration."));
  $("#policy-details-button").addEventListener("click", () => {
    const policy = state.current?.policy || {};
    showToast(`${policy.policy_id || "Police"} · Franchise ${formatEuro(policy.deductible_eur)}`);
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeEvidenceJSON(); });
});
