const $ = (selector) => document.querySelector(selector);
const state = { session: null, clientClaims: [], adminClaims: [], selectedAdminId: null, benchmark: [] };

const statusNames = {
  ready_for_admin: "Prêt pour le gestionnaire",
  needs_human_review: "Revue humaine nécessaire",
  in_review: "En cours de revue",
  awaiting_client_documents: "Pièce complémentaire demandée",
};

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function toast(message) {
  const box = $("#toast");
  box.textContent = message;
  box.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => box.classList.remove("show"), 2600);
}

async function api(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  if (state.session?.csrf_token && options.method && options.method !== "GET") {
    headers["X-CSRF-Token"] = state.session.csrf_token;
  }
  const response = await fetch(url, { credentials: "same-origin", ...options, headers });
  const value = response.status === 204 ? {} : await response.json();
  if (!response.ok) throw new Error(value.error || `Erreur ${response.status}`);
  return value;
}

function showPortal(role, email) {
  $("#auth-screen").classList.add("hidden");
  $("#client-portal").classList.toggle("hidden", role !== "client");
  $("#admin-portal").classList.toggle("hidden", role !== "admin");
  if (role === "client") {
    $("#client-email").textContent = email;
    loadClientClaims();
  } else {
    $("#admin-email").textContent = email;
    loadAdminClaims();
    loadBenchmarkList();
  }
}

async function initialize() {
  try {
    const session = await api("/api/session");
    if (session.authenticated) {
      state.session = session;
      showPortal(session.role, session.email);
    }
  } catch {
    $("#login-error").textContent = "Le serveur local ne répond pas. Démarre-le avec py -m vericlaim.web.";
    $("#login-error").classList.remove("hidden");
  }
}

async function login(event) {
  event.preventDefault();
  const errorBox = $("#login-error");
  errorBox.classList.add("hidden");
  const form = new FormData(event.currentTarget);
  try {
    const session = await api("/api/login", {
      method: "POST",
      body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
    });
    state.session = session;
    showPortal(session.role, session.email);
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.classList.remove("hidden");
  }
}

async function logout() {
  try { await api("/api/logout", { method: "POST", body: "{}" }); }
  catch { /* The local session expires on server restart in this demo. */ }
  state.session = null;
  state.clientClaims = [];
  state.adminClaims = [];
  $("#client-portal").classList.add("hidden");
  $("#admin-portal").classList.add("hidden");
  $("#auth-screen").classList.remove("hidden");
  $("#login-password").value = "";
}

function statusClass(status) {
  if (status === "needs_human_review" || status === "awaiting_client_documents") return "review";
  if (status === "ready_for_admin") return "pending";
  return "";
}

function renderClientClaims() {
  const rows = state.clientClaims;
  $("#client-claim-count").textContent = `${rows.length} dossier${rows.length === 1 ? "" : "s"}`;
  $("#client-empty").classList.toggle("hidden", rows.length > 0);
  $("#client-claims-list").innerHTML = rows.map((item) => `
    <article class="claim-row">
      <span><strong>${escapeHTML(item.claim_id)}</strong><small>${escapeHTML(item.incident_type)} · ${escapeHTML(item.incident_date)}</small></span>
      <span><strong>${escapeHTML(item.description)}</strong><small>Déposé le ${escapeHTML(new Date(item.created_at).toLocaleDateString("fr-FR"))}</small></span>
      <span><strong>${item.attachments.length} pièce(s)</strong><small>${formatEuro(item.estimated_amount_eur)}</small></span>
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusNames[item.status] || item.status)}</span>
      <p class="client-status-message">${escapeHTML(item.status_message)}</p>
    </article>`).join("");
}

function formatEuro(value) {
  return new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(Number(value || 0));
}

async function loadClientClaims() {
  try {
    const result = await api("/api/client/claims");
    state.clientClaims = result.claims || [];
    renderClientClaims();
  } catch (error) { toast(`Impossible de charger vos dossiers : ${error.message}`); }
}

function openClaimForm() {
  $("#claim-modal").classList.remove("hidden");
  $("#claim-form-error").classList.add("hidden");
}
function closeClaimForm() { $("#claim-modal").classList.add("hidden"); }

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(",", 2)[1] });
    reader.onerror = () => reject(new Error(`Lecture impossible : ${file.name}`));
    reader.readAsDataURL(file);
  });
}

async function submitClaim(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $("#submit-claim");
  const errorBox = $("#claim-form-error");
  const files = [...form.elements.files.files];
  errorBox.classList.add("hidden");
  if (!files.length) {
    errorBox.textContent = "Ajoute au moins une pièce jointe pour créer le dossier.";
    errorBox.classList.remove("hidden");
    return;
  }
  if (files.some((file) => file.size > 4 * 1024 * 1024)) {
    errorBox.textContent = "Chaque fichier doit faire 4 Mo maximum.";
    errorBox.classList.remove("hidden");
    return;
  }
  if (files.length > 8 || files.reduce((sum, file) => sum + file.size, 0) > 12 * 1024 * 1024) {
    errorBox.textContent = "Limite : 8 fichiers et 12 Mo au total.";
    errorBox.classList.remove("hidden");
    return;
  }
  button.disabled = true;
  button.textContent = "Envoi et analyse…";
  try {
    const formData = new FormData(form);
    const uploaded = await Promise.all(files.map(readFile));
    const result = await api("/api/client/claims", {
      method: "POST",
      body: JSON.stringify({
        incident_date: formData.get("incident_date"),
        incident_type: formData.get("incident_type"),
        policy_id: formData.get("policy_id"),
        estimated_amount_eur: formData.get("estimated_amount_eur"),
        description: formData.get("description"),
        files: uploaded,
      }),
    });
    closeClaimForm();
    form.reset();
    $("#upload-file-names").textContent = "Choisir des fichiers";
    await loadClientClaims();
    toast(`${result.claim_id} reçu. Statut : ${statusNames[result.status] || result.status}.`);
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.classList.remove("hidden");
  } finally {
    button.disabled = false;
    button.innerHTML = "Envoyer le dossier →";
  }
}

function renderAdminQueue() {
  const rows = state.adminClaims;
  $("#admin-claim-count").textContent = `${rows.length} dossier${rows.length === 1 ? "" : "s"}`;
  $("#admin-empty").classList.toggle("hidden", rows.length > 0);
  $("#admin-claims-list").innerHTML = rows.map((item) => `
    <button class="claim-row ${state.selectedAdminId === item.claim_id ? "selected" : ""}" data-admin-claim="${escapeHTML(item.claim_id)}">
      <span><strong>${escapeHTML(item.claim_id)}</strong><small>${escapeHTML(item.incident_type)} · ${escapeHTML(item.incident_date)}</small></span>
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusNames[item.status] || item.status)}</span>
      <span class="queue-meta"><small>${escapeHTML(item.owner_email)}</small><small>${item.attachments.length} pièce(s) · ${formatEuro(item.estimated_amount_eur)}</small></span>
    </button>`).join("");
  document.querySelectorAll("[data-admin-claim]").forEach((button) => button.addEventListener("click", () => {
    state.selectedAdminId = button.dataset.adminClaim;
    const selected = rows.find((item) => item.claim_id === state.selectedAdminId);
    renderAdminQueue();
    renderAdminDetail(selected);
  }));
}

function renderAdminDetail(item) {
  if (!item) return;
  const detail = $("#admin-claim-detail");
  detail.classList.remove("hidden");
  $(".detail-placeholder").classList.add("hidden");
  const reasons = (item.human_review_reasons || []).length
    ? `<p class="detail-section-title">Pourquoi une revue humaine est demandée</p><ul class="reason-list">${item.human_review_reasons.map((reason) => `<li>${escapeHTML(reason)}</li>`).join("")}</ul>`
    : "";
  const evidence = item.evidence_store?.evidences || [];
  detail.innerHTML = `
    <div class="detail-header"><div><p class="eyebrow">${escapeHTML(item.claim_id)}</p><h2>${escapeHTML(statusNames[item.status] || item.status)}</h2></div><span class="claim-status ${statusClass(item.status)}">${escapeHTML(item.status)}</span></div>
    <p class="detail-description">${escapeHTML(item.description)}</p>
    <div class="detail-facts"><div><span>CLIENT DÉMO</span><strong>${escapeHTML(item.owner_email)}</strong></div><div><span>POLICE</span><strong>${escapeHTML(item.policy_id)}</strong></div><div><span>DATE DÉCLARÉE</span><strong>${escapeHTML(item.incident_date)}</strong></div><div><span>MONTANT DÉCLARÉ</span><strong>${formatEuro(item.estimated_amount_eur)}</strong></div></div>
    <p class="detail-section-title">Pièces jointes</p>
    ${(item.attachments || []).map((file, index) => `<div class="admin-file"><a href="/api/admin/claims/${encodeURIComponent(item.claim_id)}/files/${index}" target="_blank" rel="noopener">${escapeHTML(file.filename)}</a><small>${escapeHTML(file.type)} · ${(file.size_bytes / 1024).toFixed(0)} Ko</small></div>`).join("")}
    ${reasons}
    <p class="detail-section-title">Preuves extraites (${evidence.length})</p>
    ${evidence.length ? evidence.map((row) => `<div class="admin-file"><span><strong>${escapeHTML(row.evidence_id)}</strong><br>${escapeHTML(row.claim)}</span><small>${Math.round(row.confidence * 100)}%</small></div>`).join("") : `<small>Aucune preuve structurée disponible.</small>`}
    <div class="admin-note"><strong>Décision finale :</strong> non calculée dans cette version. Les modules RAG, fraude et arbitrage restent à intégrer.</div>
    <div class="admin-actions"><button class="primary" data-status="in_review">Prendre en charge</button><button data-status="needs_human_review">Revue humaine</button><button data-status="awaiting_client_documents">Demander des pièces</button></div>`;
  detail.querySelectorAll("[data-status]").forEach((button) => button.addEventListener("click", () => updateClaimStatus(item.claim_id, button.dataset.status)));
}

async function loadAdminClaims() {
  try {
    const result = await api("/api/admin/claims");
    state.adminClaims = result.claims || [];
    renderAdminQueue();
    if (state.selectedAdminId) renderAdminDetail(state.adminClaims.find((item) => item.claim_id === state.selectedAdminId));
  } catch (error) { toast(`Impossible de charger la file : ${error.message}`); }
}

async function updateClaimStatus(claimId, status) {
  const defaultMessages = {
    in_review: "Le gestionnaire a pris le dossier en charge.",
    needs_human_review: "Une vérification humaine complémentaire est nécessaire.",
    awaiting_client_documents: "Merci d’ajouter les pièces demandées à votre dossier.",
  };
  try {
    await api(`/api/admin/claims/${encodeURIComponent(claimId)}/status`, {
      method: "POST", body: JSON.stringify({ status, message: defaultMessages[status] }),
    });
    await loadAdminClaims();
    const updated = state.adminClaims.find((item) => item.claim_id === claimId);
    renderAdminDetail(updated);
    toast("Le statut est visible dans l’espace client.");
  } catch (error) { toast(error.message); }
}

async function loadBenchmarkList() {
  try {
    const result = await api("/api/cases");
    state.benchmark = result.cases || [];
    $("#benchmark-select").innerHTML = state.benchmark.map((item) => `<option value="${escapeHTML(item.claim_id)}">${escapeHTML(item.claim_id)} · ${escapeHTML(item.incident_type)}</option>`).join("");
    if (state.benchmark.length) await loadBenchmark(state.benchmark[0].claim_id);
  } catch (error) { toast(`Cas de référence indisponibles : ${error.message}`); }
}

async function loadBenchmark(claimId) {
  try {
    const data = await api(`/api/cases/${encodeURIComponent(claimId)}`);
    const reference = data.benchmark_reference || {};
    $("#benchmark-detail").innerHTML = `
      <div class="benchmark-card"><span>VALIDATION DES ENTRÉES</span><strong>${escapeHTML(data.validation.status)}</strong></div>
      <div class="benchmark-card"><span>PREUVES EXTRAITES</span><strong>${data.evidence_store.evidences.length}</strong></div>
      <div class="benchmark-card"><span>ATTENDU DU JEU (PAS UNE DÉCISION)</span><strong>${escapeHTML(reference.route)}</strong></div>
      <div class="benchmark-card"><span>CLAUSES DE RÉFÉRENCE</span><strong>${escapeHTML((reference.required_citations || []).join(", "))}</strong></div>
      <details class="benchmark-evidence"><summary>Inspecter les preuves structurées</summary><pre>${escapeHTML(JSON.stringify(data.evidence_store, null, 2))}</pre></details>`;
  } catch (error) { toast(error.message); }
}

document.addEventListener("DOMContentLoaded", () => {
  initialize();
  $("#login-form").addEventListener("submit", login);
  document.querySelectorAll("[data-demo]").forEach((button) => button.addEventListener("click", () => {
    const client = button.dataset.demo === "client";
    $("#login-email").value = client ? "client@neurax.demo" : "admin@neurax.demo";
    $("#login-password").value = client ? "client-demo" : "admin-demo";
  }));
  document.querySelectorAll("[data-logout]").forEach((button) => button.addEventListener("click", logout));
  $("#new-claim-button").addEventListener("click", openClaimForm);
  $("#empty-new-claim").addEventListener("click", openClaimForm);
  document.querySelectorAll("[data-close-claim]").forEach((button) => button.addEventListener("click", closeClaimForm));
  $("#claim-modal").addEventListener("click", (event) => { if (event.target.id === "claim-modal") closeClaimForm(); });
  $("#claim-form").addEventListener("submit", submitClaim);
  $("#claim-form").elements.files.addEventListener("change", (event) => {
    const names = [...event.target.files].map((file) => file.name);
    $("#upload-file-names").textContent = names.length ? names.join(", ") : "Choisir des fichiers";
  });
  $("#refresh-admin").addEventListener("click", () => loadAdminClaims().then(() => toast("File actualisée")));
  $("#refresh-client").addEventListener("click", () => loadClientClaims().then(() => toast("Dossiers actualisés")));
  $("#benchmark-select").addEventListener("change", (event) => loadBenchmark(event.target.value));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeClaimForm();
  });
});
