const $ = (selector) => document.querySelector(selector);
const state = { session: null, clientClaims: [], adminClaims: [], clientComplaints: [], adminComplaints: [], selectedAdminId: null, benchmark: [], language: "fr", config: {} };
const translations = {
  fr: { awaiting_human_approval:"À valider par un gestionnaire", needs_human_review:"Revue humaine nécessaire", fraud_review:"Revue fraude nécessaire", in_review:"En cours de revue", awaiting_client_documents:"Pièce complémentaire demandée", decision_email_pending:"Email résultat à envoyer", decision_call_pending:"Appel client à effectuer", decision_sent:"Résultat communiqué", received:"Reçue", resolved:"Résolue", guide_title:"Comment votre dossier est traité", guide_intro:"Suivez les étapes depuis cet espace.", guide_step1:"Déposer le dossier", guide_step1_desc:"Formulaire, devis et pièces lisibles.", guide_step2:"Vérifier les pièces", guide_step2_desc:"Les informations sont extraites et recoupées.", guide_step3:"Valider avec un humain", guide_step3_desc:"Un gestionnaire examine les preuves avant le résultat.", guide_step4:"Recevoir le suivi", guide_step4_desc:"Le statut est actualisé dans votre espace.", guide_time_label:"Délai indicatif :", guide_time_note:"Estimation de démonstration, non confirmée par AXA.", complaint_title:"Déposer une réclamation", complaint_intro:"Votre message sera ajouté à la file du gestionnaire.", complaint_submit:"Envoyer la réclamation", result_recommendation:"Recommandation du prototype (non finale)", final_result:"Résultat approuvé par le gestionnaire", human_approval:"Validation humaine obligatoire", outcome:"Résultat humain", delivery:"Communication au client", email:"Email", call:"Appel téléphonique", approve_send:"Valider et transmettre", call_done:"Confirmer que l’appel a été effectué", evidence_highlights:"Points de vérification", no_recommendation:"Aucune recommandation automatique. Examiner les pièces et consigner le résultat humain.", complaint_empty:"Aucune réclamation enregistrée.", take_case:"Prendre en charge", request_review:"Revue humaine", request_docs:"Demander des pièces", covered:"Couvert", not_covered:"Non couvert", undetermined:"Indéterminé", support:"Tél." },
  en: { awaiting_human_approval:"Awaiting manager approval", needs_human_review:"Human review required", fraud_review:"Fraud review required", in_review:"Under review", awaiting_client_documents:"Documents requested", decision_email_pending:"Result email pending", decision_call_pending:"Client call pending", decision_sent:"Result communicated", received:"Received", resolved:"Resolved", guide_title:"How your claim is reviewed", guide_intro:"Follow each step from this space.", guide_step1:"Submit your claim", guide_step1_desc:"Form, estimate and readable files.", guide_step2:"Check the documents", guide_step2_desc:"Information is extracted and cross-checked.", guide_step3:"Human validation", guide_step3_desc:"A manager reviews evidence before any result.", guide_step4:"Track the outcome", guide_step4_desc:"Your claim status is updated here.", guide_time_label:"Estimated timeline:", guide_time_note:"Demo estimate, not an official AXA timeline.", complaint_title:"Submit a complaint", complaint_intro:"Your message will be added to the manager queue.", complaint_submit:"Send complaint", result_recommendation:"Prototype recommendation (not final)", final_result:"Manager-approved result", human_approval:"Human approval required", outcome:"Human outcome", delivery:"Client communication", email:"Email", call:"Phone call", approve_send:"Approve and communicate", call_done:"Confirm call completed", evidence_highlights:"Evidence highlights", no_recommendation:"No automated recommendation. Review the files and record a human outcome.", complaint_empty:"No complaints submitted.", take_case:"Take case", request_review:"Human review", request_docs:"Request documents", covered:"Covered", not_covered:"Not covered", undetermined:"Undetermined", support:"Phone" },
  ar: { awaiting_human_approval:"بانتظار موافقة المسؤول", needs_human_review:"يتطلب مراجعة بشرية", fraud_review:"يتطلب مراجعة الاحتيال", in_review:"قيد المراجعة", awaiting_client_documents:"الوثائق المطلوبة", decision_email_pending:"إرسال النتيجة بالبريد معلّق", decision_call_pending:"اتصال العميل معلّق", decision_sent:"تم إبلاغ النتيجة", received:"تم الاستلام", resolved:"تم الحل", guide_title:"كيف تتم مراجعة ملفك", guide_intro:"تابع كل مرحلة من هذه المساحة.", guide_step1:"إرسال الملف", guide_step1_desc:"الاستمارة والتقدير والوثائق الواضحة.", guide_step2:"التحقق من الوثائق", guide_step2_desc:"استخراج المعلومات ومقارنتها.", guide_step3:"موافقة بشرية", guide_step3_desc:"يراجع المسؤول الأدلة قبل أي نتيجة.", guide_step4:"متابعة النتيجة", guide_step4_desc:"ستجد تحديث الحالة هنا.", guide_time_label:"المدة التقديرية:", guide_time_note:"تقدير تجريبي وليس مدة رسمية من AXA.", complaint_title:"تقديم تظلّم", complaint_intro:"ستضاف رسالتك إلى قائمة المسؤول.", complaint_submit:"إرسال التظلّم", result_recommendation:"توصية النموذج الأولي (غير نهائية)", final_result:"نتيجة وافق عليها المسؤول", human_approval:"الموافقة البشرية إلزامية", outcome:"النتيجة البشرية", delivery:"إبلاغ العميل", email:"بريد إلكتروني", call:"اتصال هاتفي", approve_send:"الموافقة والإبلاغ", call_done:"تأكيد إجراء الاتصال", evidence_highlights:"أهم نقاط التحقق", no_recommendation:"لا توجد توصية آلية. راجع الوثائق وسجل النتيجة البشرية.", complaint_empty:"لا توجد تظلّمات مسجلة.", take_case:"استلام الملف", request_review:"مراجعة بشرية", request_docs:"طلب وثائق", covered:"مغطى", not_covered:"غير مغطى", undetermined:"غير محدد", support:"الهاتف" }
};
const t = (key) => translations[state.language]?.[key] || translations.fr[key] || key;
const statusLabel = (status) => t(status) || status;

function applyLanguage(language) {
  state.language = ["fr", "ar", "en"].includes(language) ? language : "fr";
  localStorage.setItem("vericlaim-language", state.language);
  document.documentElement.lang = state.language;
  document.documentElement.dir = state.language === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-language]").forEach((select) => { select.value = state.language; });
  document.querySelectorAll("[data-i18n]").forEach((node) => { node.textContent = t(node.dataset.i18n); });
  if (state.session?.role === "client") { renderClientClaims(); renderClientComplaints(); }
  if (state.session?.role === "admin") { renderAdminQueue(); renderAdminComplaints(); if (state.selectedAdminId) renderAdminDetail(state.adminClaims.find((row) => row.claim_id === state.selectedAdminId)); }
}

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
    loadClientComplaints();
  } else {
    $("#admin-email").textContent = email;
    loadAdminClaims();
    loadAdminComplaints();
    loadBenchmarkList();
  }
}

async function initialize() {
  applyLanguage(localStorage.getItem("vericlaim-language") || "fr");
  try {
    state.config = await api("/api/config");
    $("#review-time-estimate").textContent = state.config.review_time_estimate || "à confirmer";
    $("#support-phone").textContent = state.config.support_phone || "à configurer";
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
  if (["needs_human_review", "awaiting_client_documents", "fraud_review", "awaiting_human_approval", "decision_call_pending", "decision_email_pending"].includes(status)) return "review";
  if (status === "in_review") return "pending";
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
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span>
      <p class="client-status-message">${escapeHTML(item.status_message)}</p>
      ${item.final_decision ? `<p class="client-status-message"><strong>${escapeHTML(t("final_result"))} :</strong> ${escapeHTML(t(item.final_decision.decision))}</p>` : ""}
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

function renderClientComplaints() {
  const box = $("#client-complaints-list");
  if (!box) return;
  box.innerHTML = state.clientComplaints.length ? state.clientComplaints.map((row) => `
    <article class="complaint-row"><strong>${escapeHTML(row.complaint_id)}</strong><span>${escapeHTML(row.subject)}</span><small>${escapeHTML(statusLabel(row.status))} · ${escapeHTML(new Date(row.created_at).toLocaleDateString())}</small></article>`).join("")
    : `<p class="muted">${escapeHTML(t("complaint_empty"))}</p>`;
}

async function loadClientComplaints() {
  try {
    const result = await api("/api/client/complaints");
    state.clientComplaints = result.complaints || [];
    renderClientComplaints();
  } catch (error) { toast(`Impossible de charger les réclamations : ${error.message}`); }
}

function renderAdminComplaints() {
  const box = $("#admin-complaints-list");
  if (!box) return;
  const rows = state.adminComplaints;
  const pending = rows.filter((row) => row.status !== "resolved").length;
  $("#admin-complaint-badge").textContent = pending ? String(pending) : "";
  box.innerHTML = rows.length ? rows.map((row) => `
    <article class="complaint-row"><div><strong>${escapeHTML(row.complaint_id)}</strong><small>${escapeHTML(row.owner_email)}${row.claim_id ? ` · ${escapeHTML(row.claim_id)}` : ""}</small></div><strong>${escapeHTML(row.subject)}</strong><p>${escapeHTML(row.message)}</p><div class="complaint-actions"><span class="claim-status ${row.status === "resolved" ? "" : "review"}">${escapeHTML(statusLabel(row.status))}</span>${row.status !== "resolved" ? `<button class="outline-button small-button" data-resolve-complaint="${escapeHTML(row.complaint_id)}">${escapeHTML(t("resolved"))}</button>` : ""}</div></article>`).join("")
    : `<p class="muted">${escapeHTML(t("complaint_empty"))}</p>`;
  box.querySelectorAll("[data-resolve-complaint]").forEach((button) => button.addEventListener("click", () => updateComplaintStatus(button.dataset.resolveComplaint, "resolved")));
}

async function loadAdminComplaints() {
  try {
    const result = await api("/api/admin/complaints");
    state.adminComplaints = result.complaints || [];
    renderAdminComplaints();
  } catch (error) { toast(`Impossible de charger les réclamations : ${error.message}`); }
}

async function submitComplaint(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const error = $("#complaint-error");
  error.classList.add("hidden");
  const fields = new FormData(form);
  try {
    const result = await api("/api/client/complaints", { method: "POST", body: JSON.stringify(Object.fromEntries(fields)) });
    form.reset();
    await loadClientComplaints();
    toast(`Réclamation ${result.complaint.complaint_id} enregistrée.`);
  } catch (err) { error.textContent = err.message; error.classList.remove("hidden"); }
}

async function updateComplaintStatus(complaintId, status) {
  try {
    await api(`/api/admin/complaints/${encodeURIComponent(complaintId)}/status`, { method: "POST", body: JSON.stringify({ status }) });
    await loadAdminComplaints();
    toast("Réclamation mise à jour.");
  } catch (error) { toast(error.message); }
}

async function submitHumanReview(event, claimId, action = "approve") {
  if (event) event.preventDefault();
  const form = event?.currentTarget;
  const payload = ["complete_call", "retry_email"].includes(action) ? { action } : { action, ...Object.fromEntries(new FormData(form)) };
  try {
    await api(`/api/admin/claims/${encodeURIComponent(claimId)}/review`, { method: "POST", body: JSON.stringify(payload) });
    await loadAdminClaims();
    renderAdminDetail(state.adminClaims.find((item) => item.claim_id === claimId));
    toast(action === "complete_call" ? "Appel enregistré." : "Validation humaine enregistrée.");
  } catch (error) { toast(error.message); }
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
    toast(`${result.claim_id} reçu. Statut : ${statusLabel(result.status)}.`);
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
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span>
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
  const attrs = evidence.reduce((all, row) => Object.assign(all, row.attributes || {}), {});
  const highlights = [
    ["Date du sinistre", attrs.incident_date],
    ["Date du devis", attrs.estimate_date],
    ["Montant du devis", attrs.amount_eur != null ? formatEuro(attrs.amount_eur) : null],
    ["Franchise police", attrs.deductible_eur != null ? formatEuro(attrs.deductible_eur) : null],
    ["Garanties", Array.isArray(attrs.coverage) ? attrs.coverage.join(", ") : null],
    ["Cohérence", item.evidence_store?.consistency?.status],
  ].filter(([, value]) => value);
  const highlightPanel = `<section class="evidence-highlights"><p class="detail-section-title">${escapeHTML(t("evidence_highlights"))}</p>${highlights.map(([label, value]) => `<div><span>${escapeHTML(label)}</span><strong>${escapeHTML(value)}</strong></div>`).join("")}</section>`;
  const decisionPanel = item.decision
    ? `<section class="decision-summary"><p class="detail-section-title">${escapeHTML(t("result_recommendation"))}</p><strong>${escapeHTML(t(item.decision.decision))} · ${escapeHTML(statusLabel(item.decision.route))}</strong><p>${escapeHTML(item.decision.explanation)}</p><small>Risque indicatif : ${Math.round(Number(item.decision.fraud_score || 0) * 100)}% · Confiance : ${Math.round(Number(item.decision.confidence || 0) * 100)}%</small><p><small>Preuves : ${escapeHTML((item.decision.evidence_ids || []).join(", ") || "aucune")} · Clauses : ${escapeHTML((item.decision.contract_clauses || []).join(", ") || "aucune")}</small></p><p class="human-approval-note">${escapeHTML(t("human_approval"))}</p></section>`
    : `<div class="admin-note"><strong>${escapeHTML(t("no_recommendation"))}</strong></div>`;
  const finalPanel = item.final_decision
    ? `<section class="final-decision"><p class="detail-section-title">${escapeHTML(t("final_result"))}</p><strong>${escapeHTML(t(item.final_decision.decision))}</strong><p>Canal : ${escapeHTML(t(item.final_decision.delivery_channel))} · Notification : ${escapeHTML(item.final_decision.notification_status || "—")}</p>${item.status === "decision_call_pending" ? `<button class="primary-button" id="complete-call">${escapeHTML(t("call_done"))}</button>` : ""}${item.status === "decision_email_pending" ? `<button class="primary-button" id="retry-email">Réessayer l’envoi de l’email</button>` : ""}</section>`
    : `<form id="human-review-form" class="human-review-form"><strong>${escapeHTML(t("human_approval"))}</strong><label>${escapeHTML(t("outcome"))}<select name="outcome"><option value="covered">${escapeHTML(t("covered"))}</option><option value="not_covered">${escapeHTML(t("not_covered"))}</option><option value="undetermined">${escapeHTML(t("undetermined"))}</option></select></label><label>${escapeHTML(t("delivery"))}<select name="delivery_channel"><option value="email">${escapeHTML(t("email"))}</option><option value="call">${escapeHTML(t("call"))}</option></select></label><button class="primary-button" type="submit">${escapeHTML(t("approve_send"))}</button></form>`;
  detail.innerHTML = `
    <div class="detail-header"><div><p class="eyebrow">${escapeHTML(item.claim_id)}</p><h2>${escapeHTML(statusLabel(item.status))}</h2></div><span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span></div>
    <p class="detail-description">${escapeHTML(item.description)}</p>
    <div class="detail-facts"><div><span>CLIENT DÉMO</span><strong>${escapeHTML(item.owner_email)}</strong></div><div><span>POLICE</span><strong>${escapeHTML(item.policy_id)}</strong></div><div><span>DATE DÉCLARÉE</span><strong>${escapeHTML(item.incident_date)}</strong></div><div><span>MONTANT DÉCLARÉ</span><strong>${formatEuro(item.estimated_amount_eur)}</strong></div></div>
    <p class="detail-section-title">Pièces jointes</p>
    ${(item.attachments || []).map((file, index) => `<div class="admin-file"><a href="/api/admin/claims/${encodeURIComponent(item.claim_id)}/files/${index}" target="_blank" rel="noopener">${escapeHTML(file.filename)}</a><small>${escapeHTML(file.type)} · ${(file.size_bytes / 1024).toFixed(0)} Ko</small></div>`).join("")}
    ${reasons}
    ${highlightPanel}
    <p class="detail-section-title">Preuves extraites (${evidence.length})</p>
    ${evidence.length ? evidence.map((row) => `<div class="admin-file"><span><strong>${escapeHTML(row.evidence_id)}</strong><br>${escapeHTML(row.claim)}</span><small>${Math.round(row.confidence * 100)}%</small></div>`).join("") : `<small>Aucune preuve structurée disponible.</small>`}
    ${decisionPanel}
    ${finalPanel}
    <div class="admin-actions"><button class="primary" data-status="in_review">${escapeHTML(t("take_case"))}</button><button data-status="needs_human_review">${escapeHTML(t("request_review"))}</button><button data-status="awaiting_client_documents">${escapeHTML(t("request_docs"))}</button></div>`;
  detail.querySelectorAll("[data-status]").forEach((button) => button.addEventListener("click", () => updateClaimStatus(item.claim_id, button.dataset.status)));
  const reviewForm = $("#human-review-form");
  if (reviewForm) reviewForm.addEventListener("submit", (event) => submitHumanReview(event, item.claim_id));
  const completeCall = $("#complete-call");
  if (completeCall) completeCall.addEventListener("click", () => submitHumanReview(null, item.claim_id, "complete_call"));
  const retryEmail = $("#retry-email");
  if (retryEmail) retryEmail.addEventListener("click", () => submitHumanReview(null, item.claim_id, "retry_email"));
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
  document.querySelectorAll("[data-language]").forEach((select) => select.addEventListener("change", () => applyLanguage(select.value)));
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
  $("#complaint-form").addEventListener("submit", submitComplaint);
  $("#claim-form").elements.files.addEventListener("change", (event) => {
    const names = [...event.target.files].map((file) => file.name);
    $("#upload-file-names").textContent = names.length ? names.join(", ") : "Choisir des fichiers";
  });
  $("#refresh-admin").addEventListener("click", () => loadAdminClaims().then(() => toast("File actualisée")));
  $("#refresh-complaints").addEventListener("click", loadAdminComplaints);
  $("#refresh-client").addEventListener("click", () => loadClientClaims().then(() => toast("Dossiers actualisés")));
  $("#benchmark-select").addEventListener("change", (event) => loadBenchmark(event.target.value));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeClaimForm();
  });
});
