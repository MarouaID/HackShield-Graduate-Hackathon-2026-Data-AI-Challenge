const $ = (selector) => document.querySelector(selector);
const state = { session: null, clientClaims: [], adminClaims: [], clientComplaints: [], adminComplaints: [], selectedAdminId: null, benchmark: [], language: "fr", config: {} };
const translations = {
  fr: { awaiting_human_approval:"À valider par un gestionnaire", needs_human_review:"Revue humaine nécessaire", fraud_review:"Revue fraude nécessaire", in_review:"En cours de revue", awaiting_client_documents:"Pièce complémentaire demandée", decision_call_pending:"Appel client à effectuer", decision_sent:"Résultat communiqué", received:"Reçue", resolved:"Résolue", guide_title:"Comment votre dossier est traité", guide_intro:"Suivez les étapes depuis cet espace.", guide_step1:"Déposer le dossier", guide_step1_desc:"Formulaire, devis et pièces lisibles.", guide_step2:"Vérifier les pièces", guide_step2_desc:"Les informations sont extraites et recoupées.", guide_step3:"Valider avec un humain", guide_step3_desc:"Un gestionnaire examine les preuves avant le résultat.", guide_step4:"Recevoir le suivi", guide_step4_desc:"Le statut est actualisé dans votre espace.", guide_time_label:"Délai indicatif :", guide_time_note:"Estimation de démonstration, non confirmée par AXA.", complaint_title:"Déposer une réclamation", complaint_intro:"Votre message sera ajouté à la file du gestionnaire.", complaint_submit:"Envoyer la réclamation", result_recommendation:"Recommandation du prototype (non finale)", final_result:"Résultat approuvé par le gestionnaire", human_approval:"Validation humaine obligatoire", outcome:"Résultat humain", delivery:"Communication au client", call:"Appel téléphonique", call_status:"Statut de l’appel", call_pending:"Appel à effectuer", call_recorded_by_human_agent:"Appel effectué", approve_send:"Valider et transmettre", call_done:"Confirmer que l’appel a été effectué", evidence_highlights:"Points de vérification", no_recommendation:"Aucune recommandation automatique. Examiner les pièces et consigner le résultat humain.", complaint_empty:"Aucune réclamation enregistrée.", take_case:"Prendre en charge", request_review:"Revue humaine", request_docs:"Demander des pièces", covered:"Couvert", not_covered:"Non couvert", undetermined:"Indéterminé", support:"Tél." },
  en: { awaiting_human_approval:"Awaiting manager approval", needs_human_review:"Human review required", fraud_review:"Fraud review required", in_review:"Under review", awaiting_client_documents:"Documents requested", decision_call_pending:"Client call pending", decision_sent:"Result communicated", received:"Received", resolved:"Resolved", guide_title:"How your claim is reviewed", guide_intro:"Follow each step from this space.", guide_step1:"Submit your claim", guide_step1_desc:"Form, estimate and readable files.", guide_step2:"Check the documents", guide_step2_desc:"Information is extracted and cross-checked.", guide_step3:"Human validation", guide_step3_desc:"A manager reviews evidence before any result.", guide_step4:"Track the outcome", guide_step4_desc:"Your claim status is updated here.", guide_time_label:"Estimated timeline:", guide_time_note:"Demo estimate, not an official AXA timeline.", complaint_title:"Submit a complaint", complaint_intro:"Your message will be added to the manager queue.", complaint_submit:"Send complaint", result_recommendation:"Prototype recommendation (not final)", final_result:"Manager-approved result", human_approval:"Human approval required", outcome:"Human outcome", delivery:"Client communication", call:"Phone call", call_status:"Call status", call_pending:"Call to make", call_recorded_by_human_agent:"Call completed", approve_send:"Approve and communicate", call_done:"Confirm call completed", evidence_highlights:"Evidence highlights", no_recommendation:"No automated recommendation. Review the files and record a human outcome.", complaint_empty:"No complaints submitted.", take_case:"Take case", request_review:"Human review", request_docs:"Request documents", covered:"Covered", not_covered:"Not covered", undetermined:"Undetermined", support:"Phone" },
  ar: { awaiting_human_approval:"بانتظار موافقة المسؤول", needs_human_review:"يتطلب مراجعة بشرية", fraud_review:"يتطلب مراجعة الاحتيال", in_review:"قيد المراجعة", awaiting_client_documents:"الوثائق المطلوبة", decision_call_pending:"اتصال العميل معلّق", decision_sent:"تم إبلاغ النتيجة", received:"تم الاستلام", resolved:"تم الحل", guide_title:"كيف تتم مراجعة ملفك", guide_intro:"تابع كل مرحلة من هذه المساحة.", guide_step1:"إرسال الملف", guide_step1_desc:"الاستمارة والتقدير والوثائق الواضحة.", guide_step2:"التحقق من الوثائق", guide_step2_desc:"استخراج المعلومات ومقارنتها.", guide_step3:"موافقة بشرية", guide_step3_desc:"يراجع المسؤول الأدلة قبل أي نتيجة.", guide_step4:"متابعة النتيجة", guide_step4_desc:"ستجد تحديث الحالة هنا.", guide_time_label:"المدة التقديرية:", guide_time_note:"تقدير تجريبي وليس مدة رسمية من AXA.", complaint_title:"تقديم تظلّم", complaint_intro:"ستضاف رسالتك إلى قائمة المسؤول.", complaint_submit:"إرسال التظلّم", result_recommendation:"توصية النموذج الأولي (غير نهائية)", final_result:"نتيجة وافق عليها المسؤول", human_approval:"الموافقة البشرية إلزامية", outcome:"النتيجة البشرية", delivery:"إبلاغ العميل", call:"اتصال هاتفي", call_status:"حالة الاتصال", call_pending:"اتصال مطلوب", call_recorded_by_human_agent:"تم الاتصال", approve_send:"الموافقة والإبلاغ", call_done:"تأكيد إجراء الاتصال", evidence_highlights:"أهم نقاط التحقق", no_recommendation:"لا توجد توصية آلية. راجع الوثائق وسجل النتيجة البشرية.", complaint_empty:"لا توجد تظلّمات مسجلة.", take_case:"استلام الملف", request_review:"مراجعة بشرية", request_docs:"طلب وثائق", covered:"مغطى", not_covered:"غير مغطى", undetermined:"غير محدد", support:"الهاتف" }
};
const interfaceTranslations = {
  fr: {
    brand_subtitle:"VERICLAIM", login_title:"Connexion", login_kicker:"ACCÈS À VOTRE ESPACE", login_desc:"Connectez-vous avec un compte de démonstration.", email_label:"Adresse e-mail", password_label:"Mot de passe", login_button:"Se connecter", demo_accounts:"COMPTES DE DÉMONSTRATION", demo_client:"Client", demo_admin:"Gestionnaire", demo_local:"Démo locale · données synthétiques uniquement", auth_title:"Un suivi clair. À chaque étape.", auth_intro:"Déclarez un sinistre, transmettez vos pièces et suivez son traitement depuis un espace dédié.", step_declaration:"Déclaration", step_analysis:"Analyse", step_human:"Suivi humain", prototype_notice:"Concept de démonstration · non destiné à des dossiers réels", nav_client_home:"Mon espace", nav_client_claims:"Mes dossiers", nav_complaints:"Réclamations", role_client:"ESPACE CLIENT", role_admin:"ESPACE GESTIONNAIRE", logout:"Déconnexion", demo_warning:"Mode démonstration : utilise uniquement des informations et des fichiers synthétiques. Ne dépose aucun document personnel réel.", client_welcome:"Bonjour, bienvenue dans votre espace.", client_welcome_desc:"Retrouvez vos déclarations, leur statut et les actions attendues.", new_claim:"Déclarer un sinistre", guide_kicker:"GUIDE CLIENT", claims_kicker:"VOS DOSSIERS", claims_title:"Mes déclarations", refresh:"Actualiser", no_claims:"Pas encore de déclaration", no_claims_desc:"Vos dossiers apparaîtront ici après leur dépôt.", create_claim:"Créer une déclaration", help_kicker:"AIDE ET RÉCLAMATIONS", complaint_claim:"Dossier concerné (facultatif)", subject:"Sujet", your_message:"Votre message", upload_title:"Nouvelle déclaration", upload_intro:"Les pièces sont enregistrées localement pour cette démonstration.", incident_date:"Date du sinistre", incident_type:"Type de sinistre", policy:"Police synthétique", estimated_amount:"Montant estimé (€)", description:"Description", upload_files:"Ajouter des photos et documents", upload_formats:"PDF, TXT, JPG, PNG ou WebP · 4 Mo maximum par fichier, 8 fichiers", choose_files:"Choisir des fichiers", demo_local_short:"Démo locale · aucun document réel", cancel:"Annuler", send_claim:"Envoyer le dossier →", sending_claim:"Envoi et analyse…", attachment_list:"Pièces jointes", extracted_evidence:"Preuves extraites", review_reason:"Pourquoi une revue humaine est demandée", evidence_missing:"Aucune preuve structurée disponible.", risk_label:"Risque indicatif", confidence_label:"Confiance", evidence_label:"Preuves", clauses_label:"Clauses", demo_client_label:"CLIENT DÉMO", policy_label:"POLICE", reported_date_label:"DATE DÉCLARÉE", declared_amount_label:"MONTANT DÉCLARÉ", consistency_label:"Cohérence", estimate_amount:"Montant du devis", deductible:"Franchise police", coverage:"Garanties", incident_date_highlight:"Date du sinistre", estimate_date:"Date du devis", benchmark_kicker:"JEU SYNTHÉTIQUE COMMUN", benchmark_title:"Cas de référence du hackathon", benchmark_desc:"Vérifie les sorties et la traçabilité sur les quatre dossiers.", choose_case:"Choisir un cas synthétique", validation_input:"VALIDATION DES ENTRÉES", evidence_count:"PREUVES EXTRAITES", expected_test:"ATTENDU DU JEU (PAS UNE DÉCISION)", reference_clauses:"CLAUSES DE RÉFÉRENCE", inspect_evidence:"Inspecter les preuves structurées", admin_queue_kicker:"TRAITEMENT DES DOSSIERS", admin_queue_title:"File de gestion", admin_queue_desc:"La file regroupe les nouvelles demandes, les revues et les résultats à valider.", refresh_queue:"Actualiser la file ↻", admin_claims_kicker:"DOSSIERS CLIENTS", to_process:"À traiter", empty_queue:"La file est vide", empty_queue_desc:"Les nouvelles déclarations apparaîtront ici.", select_claim:"Sélectionne un dossier", select_claim_desc:"Les faits extraits, les sources et la recommandation s’afficheront ici.", complaint_notifications:"NOTIFICATIONS CLIENTS", admin_complaints:"Réclamations", received_on:"Déposé le", claim_count_one:"dossier", claim_count_many:"dossiers", files_count_one:"pièce", files_count_many:"pièces", sent_complaint:"Envoyer la réclamation", call_channel:"Canal :", reported_amount:"Montant déclaré", file_size:"Ko", resolve_complaint:"Résolue", file_queue:"File de traitement", complaint_saved:"Réclamation enregistrée.", toast_case_updated:"Statut visible dans l’espace client.", toast_complaint_updated:"Réclamation mise à jour.", photo_only:"Choisir des fichiers", type_collision:"Collision", type_glass:"Bris de glace", type_theft:"Vol", type_mechanical:"Panne mécanique", case_received:"reçu. Statut :", language_label:"Langue", server_error:"Le serveur local ne répond pas. Démarre-le avec py -m vericlaim.web."
  },
  en: {
    brand_subtitle:"VERICLAIM", login_title:"Sign in", login_kicker:"ACCESS YOUR ACCOUNT", login_desc:"Sign in with a demo account.", email_label:"Email address", password_label:"Password", login_button:"Sign in", demo_accounts:"DEMO ACCOUNTS", demo_client:"Client", demo_admin:"Claims manager", demo_local:"Local demo · synthetic data only", auth_title:"Clear updates at every step.", auth_intro:"Report a claim, submit your documents and follow its progress in one place.", step_declaration:"Claim", step_analysis:"Review", step_human:"Human follow-up", prototype_notice:"Demo concept · not for real claims", nav_client_home:"My space", nav_client_claims:"My claims", nav_complaints:"Complaints", role_client:"CLIENT SPACE", role_admin:"MANAGER SPACE", logout:"Sign out", demo_warning:"Demo mode: use synthetic information and files only. Do not upload personal documents.", client_welcome:"Welcome to your account.", client_welcome_desc:"See your claims, their status and any actions needed.", new_claim:"Report a claim", guide_kicker:"CLIENT GUIDE", claims_kicker:"YOUR CLAIMS", claims_title:"My claims", refresh:"Refresh", no_claims:"No claims yet", no_claims_desc:"Your claims will appear here after submission.", create_claim:"Create a claim", help_kicker:"HELP AND COMPLAINTS", complaint_claim:"Related claim (optional)", subject:"Subject", your_message:"Your message", upload_title:"New claim", upload_intro:"Files are stored locally for this demonstration.", incident_date:"Incident date", incident_type:"Incident type", policy:"Synthetic policy", estimated_amount:"Estimated amount (€)", description:"Description", upload_files:"Add photos and documents", upload_formats:"PDF, TXT, JPG, PNG or WebP · 4 MB per file, up to 8 files", choose_files:"Choose files", demo_local_short:"Local demo · no real documents", cancel:"Cancel", send_claim:"Submit claim →", sending_claim:"Submitting and analysing…", attachment_list:"Attachments", extracted_evidence:"Extracted evidence", review_reason:"Why human review is needed", evidence_missing:"No structured evidence available.", risk_label:"Indicative risk", confidence_label:"Confidence", evidence_label:"Evidence", clauses_label:"Clauses", demo_client_label:"DEMO CLIENT", policy_label:"POLICY", reported_date_label:"REPORTED DATE", declared_amount_label:"DECLARED AMOUNT", consistency_label:"Consistency", estimate_amount:"Estimate amount", deductible:"Policy deductible", coverage:"Coverage", incident_date_highlight:"Incident date", estimate_date:"Estimate date", benchmark_kicker:"SHARED SYNTHETIC DATASET", benchmark_title:"Hackathon reference cases", benchmark_desc:"Inspect outputs and traceability for the four cases.", choose_case:"Choose a synthetic case", validation_input:"INPUT VALIDATION", evidence_count:"EXTRACTED EVIDENCE", expected_test:"DATASET EXPECTATION (NOT A DECISION)", reference_clauses:"REFERENCE CLAUSES", inspect_evidence:"Inspect structured evidence", admin_queue_kicker:"CLAIMS PROCESSING", admin_queue_title:"Manager queue", admin_queue_desc:"New submissions, reviews and results awaiting approval appear here.", refresh_queue:"Refresh queue ↻", admin_claims_kicker:"CLIENT CLAIMS", to_process:"To process", empty_queue:"The queue is empty", empty_queue_desc:"New claims will appear here.", select_claim:"Select a claim", select_claim_desc:"Extracted facts, sources and recommendation will appear here.", complaint_notifications:"CLIENT NOTIFICATIONS", admin_complaints:"Complaints", received_on:"Submitted", claim_count_one:"claim", claim_count_many:"claims", files_count_one:"file", files_count_many:"files", sent_complaint:"Send complaint", call_channel:"Channel:", reported_amount:"Declared amount", file_size:"KB", resolve_complaint:"Resolved", file_queue:"Manager queue", complaint_saved:"Complaint submitted.", toast_case_updated:"Status is visible in the client space.", toast_complaint_updated:"Complaint updated.", photo_only:"Choose files", type_collision:"Collision", type_glass:"Glass damage", type_theft:"Theft", type_mechanical:"Mechanical failure", case_received:"received. Status:", language_label:"Language", server_error:"The local server is not responding. Start it with py -m vericlaim.web."
  },
  ar: {
    brand_subtitle:"VERICLAIM", login_title:"تسجيل الدخول", login_kicker:"الدخول إلى حسابك", login_desc:"سجّل الدخول باستخدام حساب تجريبي.", email_label:"البريد الإلكتروني", password_label:"كلمة المرور", login_button:"دخول", demo_accounts:"حسابات تجريبية", demo_client:"العميل", demo_admin:"مسؤول المطالبات", demo_local:"عرض محلي · بيانات اصطناعية فقط", auth_title:"متابعة واضحة في كل مرحلة.", auth_intro:"قدّم مطالبة وأرسل مستنداتك وتابع تقدمها من مساحة واحدة.", step_declaration:"التصريح", step_analysis:"التحليل", step_human:"المتابعة البشرية", prototype_notice:"نموذج تجريبي · ليس للمطالبات الحقيقية", nav_client_home:"مساحتي", nav_client_claims:"ملفاتي", nav_complaints:"الشكاوى", role_client:"مساحة العميل", role_admin:"مساحة المسؤول", logout:"تسجيل الخروج", demo_warning:"وضع تجريبي: استخدم بيانات وملفات اصطناعية فقط. لا ترفع مستندات شخصية.", client_welcome:"مرحباً بك في حسابك.", client_welcome_desc:"تابع ملفاتك وحالتها والإجراءات المطلوبة.", new_claim:"التصريح بحادث", guide_kicker:"دليل العميل", claims_kicker:"ملفاتك", claims_title:"مطالباتي", refresh:"تحديث", no_claims:"لا توجد ملفات بعد", no_claims_desc:"ستظهر ملفاتك هنا بعد إرسالها.", create_claim:"إنشاء ملف", help_kicker:"المساعدة والشكاوى", complaint_claim:"الملف المعني (اختياري)", subject:"الموضوع", your_message:"رسالتك", upload_title:"ملف جديد", upload_intro:"تُحفظ الملفات محلياً لأغراض هذا العرض التجريبي.", incident_date:"تاريخ الحادث", incident_type:"نوع الحادث", policy:"بوليصة اصطناعية", estimated_amount:"المبلغ التقديري (€)", description:"الوصف", upload_files:"أضف الصور والمستندات", upload_formats:"PDF أو TXT أو JPG أو PNG أو WebP · حتى 4 ميغابايت للملف و8 ملفات", choose_files:"اختيار الملفات", demo_local_short:"عرض محلي · لا مستندات حقيقية", cancel:"إلغاء", send_claim:"إرسال الملف ←", sending_claim:"جارٍ الإرسال والتحليل…", attachment_list:"المرفقات", extracted_evidence:"الأدلة المستخرجة", review_reason:"سبب طلب المراجعة البشرية", evidence_missing:"لا توجد أدلة منظمة.", risk_label:"مؤشر المخاطر", confidence_label:"الثقة", evidence_label:"الأدلة", clauses_label:"البنود", demo_client_label:"عميل تجريبي", policy_label:"البوليصة", reported_date_label:"التاريخ المصرّح به", declared_amount_label:"المبلغ المصرّح به", consistency_label:"الاتساق", estimate_amount:"مبلغ التقدير", deductible:"مبلغ التحمل", coverage:"التغطيات", incident_date_highlight:"تاريخ الحادث", estimate_date:"تاريخ التقدير", benchmark_kicker:"مجموعة بيانات اصطناعية مشتركة", benchmark_title:"حالات مرجعية للهاكاثون", benchmark_desc:"تحقق من النتائج والتتبع في الحالات الأربع.", choose_case:"اختر حالة اصطناعية", validation_input:"التحقق من المدخلات", evidence_count:"الأدلة المستخرجة", expected_test:"المتوقع في البيانات (ليس قراراً)", reference_clauses:"البنود المرجعية", inspect_evidence:"عرض الأدلة المنظمة", admin_queue_kicker:"معالجة الملفات", admin_queue_title:"قائمة المسؤول", admin_queue_desc:"تظهر هنا الملفات الجديدة والمراجعات والنتائج التي تنتظر الموافقة.", refresh_queue:"تحديث القائمة ↻", admin_claims_kicker:"ملفات العملاء", to_process:"قيد المعالجة", empty_queue:"القائمة فارغة", empty_queue_desc:"ستظهر التصريحات الجديدة هنا.", select_claim:"اختر ملفاً", select_claim_desc:"ستظهر هنا الوقائع المستخرجة والمصادر والتوصية.", complaint_notifications:"إشعارات العملاء", admin_complaints:"الشكاوى", received_on:"أُرسل في", claim_count_one:"ملف", claim_count_many:"ملفات", files_count_one:"مرفق", files_count_many:"مرفقات", sent_complaint:"إرسال الشكوى", call_channel:"القناة:", reported_amount:"المبلغ المصرّح به", file_size:"كيلوبايت", resolve_complaint:"تم الحل", file_queue:"قائمة المعالجة", complaint_saved:"تم تسجيل الشكوى.", toast_case_updated:"أصبحت الحالة ظاهرة في مساحة العميل.", toast_complaint_updated:"تم تحديث الشكوى.", photo_only:"اختيار الملفات", type_collision:"اصطدام", type_glass:"كسر الزجاج", type_theft:"سرقة", type_mechanical:"عطل ميكانيكي", case_received:"تم الاستلام. الحالة:", language_label:"اللغة", server_error:"الخادم المحلي لا يستجيب. شغّله بالأمر py -m vericlaim.web."
  }
};
Object.assign(interfaceTranslations.fr, { contact_phone:"Téléphone pour contacter le client", phone_demo_note:"Démo uniquement : saisis une valeur fictive, jamais un vrai numéro.", client_phone_label:"TÉLÉPHONE CLIENT" });
Object.assign(interfaceTranslations.en, { contact_phone:"Client phone number", phone_demo_note:"Demo only: enter a fictional value, never a real number.", client_phone_label:"CLIENT PHONE" });
Object.assign(interfaceTranslations.ar, { contact_phone:"رقم هاتف العميل للتواصل", phone_demo_note:"للعرض فقط: أدخل رقماً وهمياً وليس رقم حقيقي.", client_phone_label:"هاتف العميل" });
for (const language of Object.keys(interfaceTranslations)) Object.assign(translations[language], interfaceTranslations[language]);
const dynamicTranslations = {
  fr: { claim_one:"dossier", claim_many:"dossiers", file_one:"pièce", file_many:"pièces", risk:"Risque indicatif", confidence:"Confiance", evidence:"Preuves", clauses:"Clauses", incident_date_label:"Date du sinistre", estimate_date_label:"Date du devis", estimate_amount_label:"Montant du devis", deductible_label:"Franchise police", coverage_label:"Garanties", consistency_label:"Cohérence", no_evidence:"Aucune preuve structurée disponible.", no_reasons:"Pourquoi une revue humaine est demandée", attachment_label:"Pièces jointes", demo_client_label:"CLIENT DÉMO", policy_label:"POLICE", reported_date_label:"DATE DÉCLARÉE", declared_amount_label:"MONTANT DÉCLARÉ", clause_test_label:"ATTENDU DU JEU (PAS UNE DÉCISION)", evidence_test_label:"PREUVES EXTRAITES", reference_clause_label:"CLAUSES DE RÉFÉRENCE", input_validation_label:"VALIDATION DES ENTRÉES", inspect_evidence_label:"Inspecter les preuves structurées", locale:"fr-FR", upload_needed:"Ajoute au moins une pièce jointe pour créer le dossier.", upload_single_limit:"Chaque fichier doit faire 4 Mo maximum.", upload_total_limit:"Limite : 8 fichiers et 12 Mo au total.", claim_uploading:"Envoi et analyse…", file_picker:"Choisir des fichiers", server_offline:"Le serveur local ne répond pas. Démarre-le avec py -m vericlaim.web.", complaint_load_error:"Impossible de charger les réclamations", claims_load_error:"Impossible de charger vos dossiers", queue_load_error:"Impossible de charger la file", complaint_saved:"Réclamation enregistrée.", call_recorded:"Appel enregistré.", review_recorded:"Validation humaine enregistrée.", client_status_toast:"Le statut est visible dans l’espace client.", claim_submitted:"reçu. Statut :" },
  en: { claim_one:"claim", claim_many:"claims", file_one:"file", file_many:"files", risk:"Indicative risk", confidence:"Confidence", evidence:"Evidence", clauses:"Clauses", incident_date_label:"Incident date", estimate_date_label:"Estimate date", estimate_amount_label:"Estimate amount", deductible_label:"Policy deductible", coverage_label:"Coverage", consistency_label:"Consistency", no_evidence:"No structured evidence available.", no_reasons:"Why human review is needed", attachment_label:"Attachments", demo_client_label:"DEMO CLIENT", policy_label:"POLICY", reported_date_label:"REPORTED DATE", declared_amount_label:"DECLARED AMOUNT", clause_test_label:"DATASET EXPECTATION (NOT A DECISION)", evidence_test_label:"EXTRACTED EVIDENCE", reference_clause_label:"REFERENCE CLAUSES", input_validation_label:"INPUT VALIDATION", inspect_evidence_label:"Inspect structured evidence", locale:"en-GB", upload_needed:"Add at least one attachment to submit the claim.", upload_single_limit:"Each file must be 4 MB or smaller.", upload_total_limit:"Limit: 8 files and 12 MB total.", claim_uploading:"Submitting and analysing…", file_picker:"Choose files", server_offline:"The local server is not responding. Start it with py -m vericlaim.web.", complaint_load_error:"Could not load complaints", claims_load_error:"Could not load your claims", queue_load_error:"Could not load the queue", complaint_saved:"Complaint submitted.", call_recorded:"Call recorded.", review_recorded:"Human approval recorded.", client_status_toast:"The status is visible in the client space.", claim_submitted:"received. Status:" },
  ar: { claim_one:"ملف", claim_many:"ملفات", file_one:"مرفق", file_many:"مرفقات", risk:"مؤشر المخاطر", confidence:"الثقة", evidence:"الأدلة", clauses:"البنود", incident_date_label:"تاريخ الحادث", estimate_date_label:"تاريخ التقدير", estimate_amount_label:"مبلغ التقدير", deductible_label:"مبلغ التحمل", coverage_label:"التغطيات", consistency_label:"الاتساق", no_evidence:"لا توجد أدلة منظمة.", no_reasons:"سبب طلب المراجعة البشرية", attachment_label:"المرفقات", demo_client_label:"عميل تجريبي", policy_label:"البوليصة", reported_date_label:"التاريخ المصرّح به", declared_amount_label:"المبلغ المصرّح به", clause_test_label:"المتوقع في البيانات (ليس قراراً)", evidence_test_label:"الأدلة المستخرجة", reference_clause_label:"البنود المرجعية", input_validation_label:"التحقق من المدخلات", inspect_evidence_label:"عرض الأدلة المنظمة", locale:"ar-MA", upload_needed:"أضف مرفقاً واحداً على الأقل لإرسال الملف.", upload_single_limit:"يجب ألا يتجاوز حجم الملف 4 ميغابايت.", upload_total_limit:"الحد الأقصى: 8 ملفات و12 ميغابايت إجمالاً.", claim_uploading:"جارٍ الإرسال والتحليل…", file_picker:"اختيار الملفات", server_offline:"الخادم المحلي لا يستجيب. شغّله بالأمر py -m vericlaim.web.", complaint_load_error:"تعذر تحميل الشكاوى", claims_load_error:"تعذر تحميل ملفاتك", queue_load_error:"تعذر تحميل القائمة", complaint_saved:"تم تسجيل الشكوى.", call_recorded:"تم تسجيل الاتصال.", review_recorded:"تم تسجيل الموافقة البشرية.", client_status_toast:"أصبحت الحالة ظاهرة في مساحة العميل.", claim_submitted:"تم الاستلام. الحالة:" }
};
for (const language of Object.keys(dynamicTranslations)) Object.assign(translations[language], dynamicTranslations[language]);
Object.assign(translations.fr, { automatic:"Automatique", human_review:"Revue humaine", consistent:"Cohérent", ambiguous:"Ambigu", inconsistent:"Incohérent", validated:"Validé", partial_person_a:"Extraction partielle", auth_error:"Adresse e-mail ou mot de passe incorrect.", language_label:"Langue", review_time_value:"1 à 3 jours ouvrés (estimation de démonstration)", type_bris_de_glace:"Bris de glace", type_mechanical_failure:"Panne mécanique" });
Object.assign(translations.en, { automatic:"Automatic", human_review:"Human review", consistent:"Consistent", ambiguous:"Ambiguous", inconsistent:"Inconsistent", validated:"Validated", partial_person_a:"Partial extraction", auth_error:"Incorrect email address or password.", language_label:"Language", review_time_value:"1–3 business days (demo estimate)", type_bris_de_glace:"Glass damage", type_mechanical_failure:"Mechanical failure" });
Object.assign(translations.ar, { automatic:"آلي", human_review:"مراجعة بشرية", consistent:"متسق", ambiguous:"ملتبس", inconsistent:"غير متسق", validated:"تم التحقق", partial_person_a:"استخراج جزئي", auth_error:"البريد الإلكتروني أو كلمة المرور غير صحيحة.", language_label:"اللغة", review_time_value:"من يوم إلى 3 أيام عمل (تقدير تجريبي)", type_bris_de_glace:"كسر الزجاج", type_mechanical_failure:"عطل ميكانيكي" });
Object.assign(translations.fr, { message_awaiting_human_approval:"L’analyse et les preuves attendent l’approbation d’un gestionnaire.", message_fraud_review:"Des signaux ou contradictions nécessitent une revue spécialisée.", message_needs_human_review:"Le dossier nécessite une vérification humaine avant la suite.", message_in_review:"Le gestionnaire a pris le dossier en charge.", message_awaiting_client_documents:"Des pièces complémentaires sont demandées.", status_consistent:"Cohérent", status_ambiguous:"Ambigu", status_inconsistent:"Incohérent" });
Object.assign(translations.en, { message_awaiting_human_approval:"The analysis and evidence are awaiting manager approval.", message_fraud_review:"Signals or contradictions require specialist review.", message_needs_human_review:"The claim requires human review before it can proceed.", message_in_review:"A manager is reviewing the claim.", message_awaiting_client_documents:"Additional documents have been requested.", status_consistent:"Consistent", status_ambiguous:"Ambiguous", status_inconsistent:"Inconsistent" });
Object.assign(translations.ar, { message_awaiting_human_approval:"التحليل والأدلة بانتظار موافقة المسؤول.", message_fraud_review:"تتطلب المؤشرات أو التناقضات مراجعة متخصصة.", message_needs_human_review:"يحتاج الملف إلى مراجعة بشرية قبل المتابعة.", message_in_review:"المسؤول يراجع الملف.", message_awaiting_client_documents:"تم طلب مستندات إضافية.", status_consistent:"متسق", status_ambiguous:"ملتبس", status_inconsistent:"غير متسق" });
const t = (key) => translations[state.language]?.[key] || translations.fr[key] || key;
const incidentType = (value) => t(({ collision:"type_collision", bris_de_glace:"type_bris_de_glace", theft:"type_theft", vol:"type_theft", mechanical_failure:"type_mechanical_failure" })[value] || "");
const statusMessage = (status) => translations[state.language]?.[`message_${status}`] || t(status);
function translateExplanation(text) {
  const value = String(text || "");
  const amountMatch = value.match(/([d.,]+) EUR moins la franchise de ([d.,]+) EUR/);
  if (value.startsWith("Collision couverte") && amountMatch) {
    if (state.language === "en") return `Covered collision. The eligible amount is €${amountMatch[1]} less the €${amountMatch[2]} deductible.`;
    if (state.language === "ar") return `الاصطدام مشمول بالتغطية. المبلغ المؤهل هو ${amountMatch[1]} يورو بعد خصم مبلغ التحمل ${amountMatch[2]} يورو.`;
  }
  const messages = {
    "La panne mécanique déclarée est exclue par le contrat synthétique.": { en:"The reported mechanical failure is excluded by the synthetic policy.", ar:"العطل الميكانيكي المصرّح به مستثنى بموجب البوليصة الاصطناعية." },
    "Des contradictions entre les preuves imposent une revue humaine spécialisée.": { en:"Contradictions between the evidence require specialist human review.", ar:"تتطلب التناقضات بين الأدلة مراجعة بشرية متخصصة." },
    "Une pièce justificative importante manque ; le dossier doit être revu par un humain.": { en:"An important supporting document is missing; a human must review the claim.", ar:"هناك مستند داعم مهم مفقود؛ يجب أن يراجع المسؤول الملف." },
    "Le montant du devis n'a pas pu être vérifié ; une revue humaine est nécessaire.": { en:"The repair estimate amount could not be verified; human review is required.", ar:"تعذر التحقق من مبلغ التقدير؛ المراجعة البشرية مطلوبة." },
    "Les dates nécessaires pour vérifier la période de garantie manquent.": { en:"The dates needed to verify the policy period are missing.", ar:"التواريخ اللازمة للتحقق من فترة صلاحية البوليصة غير متوفرة." },
    "La franchise de la police n'a pas pu être vérifiée.": { en:"The policy deductible could not be verified.", ar:"تعذر التحقق من مبلغ التحمل في البوليصة." },
    "Les éléments structurés disponibles ne suffisent pas à prendre une décision automatique.": { en:"The available structured evidence is insufficient for an automated recommendation.", ar:"الأدلة المنظمة المتاحة غير كافية لإصدار توصية آلية." },
  };
  return messages[value]?.[state.language] || value;
}
const statusLabel = (status) => t(status) || status;

function applyLanguage(language) {
  state.language = ["fr", "ar", "en"].includes(language) ? language : "fr";
  localStorage.setItem("vericlaim-language", state.language);
  document.documentElement.lang = state.language;
  document.documentElement.dir = state.language === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-language]").forEach((select) => { select.value = state.language; });
  document.querySelectorAll("[data-i18n]").forEach((node) => { node.textContent = t(node.dataset.i18n); });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => { node.placeholder = t(node.dataset.i18nPlaceholder); });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((node) => { node.setAttribute("aria-label", t(node.dataset.i18nAriaLabel)); });
  enforcePdfUpload();
  if (state.config) $("#review-time-estimate").textContent = t("review_time_value");
  if (state.session?.role === "client") { renderClientClaims(); renderClientComplaints(); }
  if (state.session?.role === "admin") { renderAdminQueue(); renderAdminComplaints(); if (state.selectedAdminId) renderAdminDetail(state.adminClaims.find((row) => row.claim_id === state.selectedAdminId)); }
}

function enforcePdfUpload() {
  const input = $("#claim-form")?.elements?.files;
  if (input) {
    input.accept = ".pdf";
    input.removeAttribute("multiple");
  }
  const labels = {
    fr: ["Ajouter un devis PDF", "PDF · 4 Mo maximum"],
    en: ["Add a PDF repair estimate", "PDF · 4 MB maximum"],
    ar: ["إضافة تقدير إصلاح PDF", "PDF · 4 ميغابايت كحد أقصى"],
  }[state.language];
  const title = document.querySelector('[data-i18n="upload_files"]');
  const formats = document.querySelector('[data-i18n="upload_formats"]');
  if (title && labels) title.textContent = labels[0];
  if (formats && labels) formats.textContent = labels[1];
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
  if (!response.ok) {
    const raw = value.error || `Erreur ${response.status}`;
    throw new Error(raw.includes("Adresse e-mail") ? t("auth_error") : raw);
  }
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
    $("#review-time-estimate").textContent = t("review_time_value");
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
  if (["needs_human_review", "awaiting_client_documents", "fraud_review", "awaiting_human_approval", "decision_call_pending"].includes(status)) return "review";
  if (status === "in_review") return "pending";
  return "";
}

function renderClientClaims() {
  const rows = state.clientClaims;
  $("#client-claim-count").textContent = `${rows.length} ${t(rows.length === 1 ? "claim_one" : "claim_many")}`;
  $("#client-empty").classList.toggle("hidden", rows.length > 0);
  $("#client-claims-list").innerHTML = rows.map((item) => `
    <article class="claim-row">
      <span><strong>${escapeHTML(item.claim_id)}</strong><small>${escapeHTML(incidentType(item.incident_type))} · ${escapeHTML(item.incident_date)}</small></span>
      <span><strong>${escapeHTML(item.description)}</strong><small>${escapeHTML(t("received_on"))} ${escapeHTML(new Date(item.created_at).toLocaleDateString(t("locale")))}</small></span>
      <span><strong>${item.attachments.length} ${escapeHTML(t(item.attachments.length === 1 ? "file_one" : "file_many"))}</strong><small>${formatEuro(item.estimated_amount_eur)}</small></span>
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span>
      <p class="client-status-message">${escapeHTML(statusMessage(item.status))}</p>
      ${item.final_decision ? `<p class="client-status-message"><strong>${escapeHTML(t("final_result"))} :</strong> ${escapeHTML(t(item.final_decision.decision))}</p>` : ""}
    </article>`).join("");
}

function formatEuro(value) {
  return new Intl.NumberFormat(t("locale"), { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(Number(value || 0));
}

async function loadClientClaims() {
  try {
    const result = await api("/api/client/claims");
    state.clientClaims = result.claims || [];
    renderClientClaims();
  } catch (error) { toast(`${t("claims_load_error")} : ${error.message}`); }
}

function renderClientComplaints() {
  const box = $("#client-complaints-list");
  if (!box) return;
  box.innerHTML = state.clientComplaints.length ? state.clientComplaints.map((row) => `
    <article class="complaint-row"><strong>${escapeHTML(row.complaint_id)}</strong><span>${escapeHTML(row.subject)}</span><small>${escapeHTML(statusLabel(row.status))} · ${escapeHTML(new Date(row.created_at).toLocaleDateString(t("locale")))}</small></article>`).join("")
    : `<p class="muted">${escapeHTML(t("complaint_empty"))}</p>`;
}

async function loadClientComplaints() {
  try {
    const result = await api("/api/client/complaints");
    state.clientComplaints = result.complaints || [];
    renderClientComplaints();
  } catch (error) { toast(`${t("complaint_load_error")} : ${error.message}`); }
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
  } catch (error) { toast(`${t("complaint_load_error")} : ${error.message}`); }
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
    toast(`${result.complaint.complaint_id} · ${t("complaint_saved")}`);
  } catch (err) { error.textContent = err.message; error.classList.remove("hidden"); }
}

async function updateComplaintStatus(complaintId, status) {
  try {
    await api(`/api/admin/complaints/${encodeURIComponent(complaintId)}/status`, { method: "POST", body: JSON.stringify({ status }) });
    await loadAdminComplaints();
    toast(t("toast_complaint_updated"));
  } catch (error) { toast(error.message); }
}

async function submitHumanReview(event, claimId, action = "approve") {
  if (event) event.preventDefault();
  const form = event?.currentTarget;
  const payload = action === "complete_call" ? { action } : { action, ...Object.fromEntries(new FormData(form)) };
  try {
    await api(`/api/admin/claims/${encodeURIComponent(claimId)}/review`, { method: "POST", body: JSON.stringify(payload) });
    await loadAdminClaims();
    renderAdminDetail(state.adminClaims.find((item) => item.claim_id === claimId));
    toast(action === "complete_call" ? t("call_recorded") : t("review_recorded"));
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
    errorBox.textContent = t("upload_needed");
    errorBox.classList.remove("hidden");
    return;
  }
  if (files.length !== 1 || !files[0].name.toLowerCase().endsWith(".pdf")) {
    errorBox.textContent = state.language === "en"
      ? "Select exactly one PDF file."
      : state.language === "ar"
        ? "اختر ملف PDF واحداً فقط."
        : "Sélectionne exactement un fichier PDF.";
    errorBox.classList.remove("hidden");
    return;
  }
  if (files.some((file) => file.size > 4 * 1024 * 1024)) {
    errorBox.textContent = t("upload_single_limit");
    errorBox.classList.remove("hidden");
    return;
  }
  if (files.length > 8 || files.reduce((sum, file) => sum + file.size, 0) > 12 * 1024 * 1024) {
    errorBox.textContent = t("upload_total_limit");
    errorBox.classList.remove("hidden");
    return;
  }
  button.disabled = true;
  button.textContent = t("claim_uploading");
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
        phone_number: formData.get("phone_number"),
        description: formData.get("description"),
        files: uploaded,
      }),
    });
    closeClaimForm();
    form.reset();
    $("#upload-file-names").textContent = t("file_picker");
    await loadClientClaims();
    toast(`${result.claim_id} ${t("claim_submitted")} ${statusLabel(result.status)}`);
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.classList.remove("hidden");
  } finally {
    button.disabled = false;
    button.textContent = t("send_claim");
  }
}

function renderAdminQueue() {
  const rows = state.adminClaims;
  $("#admin-claim-count").textContent = `${rows.length} ${t(rows.length === 1 ? "claim_one" : "claim_many")}`;
  $("#admin-empty").classList.toggle("hidden", rows.length > 0);
  $("#admin-claims-list").innerHTML = rows.map((item) => `
    <button class="claim-row ${state.selectedAdminId === item.claim_id ? "selected" : ""}" data-admin-claim="${escapeHTML(item.claim_id)}">
      <span><strong>${escapeHTML(item.claim_id)}</strong><small>${escapeHTML(incidentType(item.incident_type))} · ${escapeHTML(item.incident_date)}</small></span>
      <span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span>
      <span class="queue-meta"><small>${escapeHTML(item.owner_phone || "—")}</small><small>${item.attachments.length} ${escapeHTML(t(item.attachments.length === 1 ? "file_one" : "file_many"))} · ${formatEuro(item.estimated_amount_eur)}</small></span>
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
    ? `<p class="detail-section-title">${escapeHTML(t("no_reasons"))}</p><ul class="reason-list">${item.human_review_reasons.map((reason) => `<li>${escapeHTML(reason)}</li>`).join("")}</ul>`
    : "";
  const evidence = item.evidence_store?.evidences || [];
  const attrs = evidence.reduce((all, row) => Object.assign(all, row.attributes || {}), {});
  const highlights = [
    [t("incident_date_label"), attrs.incident_date],
    [t("estimate_date_label"), attrs.estimate_date],
    [t("estimate_amount_label"), attrs.amount_eur != null ? formatEuro(attrs.amount_eur) : null],
    [t("deductible_label"), attrs.deductible_eur != null ? formatEuro(attrs.deductible_eur) : null],
    [t("coverage_label"), Array.isArray(attrs.coverage) ? attrs.coverage.join(", ") : null],
    [t("consistency_label"), t(item.evidence_store?.consistency?.status)],
  ].filter(([, value]) => value);
  const highlightPanel = `<section class="evidence-highlights"><p class="detail-section-title">${escapeHTML(t("evidence_highlights"))}</p>${highlights.map(([label, value]) => `<div><span>${escapeHTML(label)}</span><strong>${escapeHTML(value)}</strong></div>`).join("")}</section>`;
  const decisionPanel = item.decision
    ? `<section class="decision-summary"><p class="detail-section-title">${escapeHTML(t("result_recommendation"))}</p><strong>${escapeHTML(t(item.decision.decision))} · ${escapeHTML(statusLabel(item.decision.route))}</strong><p>${escapeHTML(translateExplanation(item.decision.explanation))}</p><small>${escapeHTML(t("risk"))} : ${Math.round(Number(item.decision.fraud_score || 0) * 100)}% · ${escapeHTML(t("confidence"))} : ${Math.round(Number(item.decision.confidence || 0) * 100)}%</small><p><small>${escapeHTML(t("evidence"))} : ${escapeHTML((item.decision.evidence_ids || []).join(", ") || "—")} · ${escapeHTML(t("clauses"))} : ${escapeHTML((item.decision.contract_clauses || []).join(", ") || "—")}</small></p><p class="human-approval-note">${escapeHTML(t("human_approval"))}</p></section>`
    : `<div class="admin-note"><strong>${escapeHTML(t("no_recommendation"))}</strong></div>`;
  const rag = item.rag_analysis || {};
  const ragPanel = `<section class="decision-summary"><p class="detail-section-title">RAG contractuel · Ollama</p><strong>${escapeHTML(rag.status || "not_run")}${rag.model ? ` · ${escapeHTML(rag.model)}` : ""}</strong>${rag.explanation ? `<p>${escapeHTML(rag.explanation)}</p>` : ""}<small>${rag.latency_ms != null ? `Latence : ${escapeHTML(rag.latency_ms)} ms · ` : ""}Citations RAG : ${rag.status === "ok" ? "valides" : "non générées"}</small>${rag.contract_clauses?.length ? `<p><small>Clauses RAG : ${escapeHTML(rag.contract_clauses.join(", "))}</small></p>` : ""}</section>`;
  const tracePanel = item.pipeline_trace
    ? `<details class="benchmark-evidence"><summary>Trace technique du traitement</summary><pre>${escapeHTML(JSON.stringify(item.pipeline_trace, null, 2))}</pre></details>`
    : "";
  const finalPanel = item.final_decision
    ? `<section class="final-decision"><p class="detail-section-title">${escapeHTML(t("final_result"))}</p><strong>${escapeHTML(t(item.final_decision.decision))}</strong><p>${escapeHTML(t("delivery"))} : ${escapeHTML(t("call"))}</p><p>${escapeHTML(t("call_status"))} : ${escapeHTML(t(item.final_decision.call_status || "call_pending"))}</p>${item.status === "decision_call_pending" ? `<button class="primary-button" id="complete-call">${escapeHTML(t("call_done"))}</button>` : ""}</section>`
    : `<form id="human-review-form" class="human-review-form"><strong>${escapeHTML(t("human_approval"))}</strong><label>${escapeHTML(t("outcome"))}<select name="outcome"><option value="covered">${escapeHTML(t("covered"))}</option><option value="not_covered">${escapeHTML(t("not_covered"))}</option><option value="undetermined">${escapeHTML(t("undetermined"))}</option></select></label><input type="hidden" name="delivery_channel" value="call"><p class="call-only-note">${escapeHTML(t("delivery"))} : ${escapeHTML(t("call"))}</p><button class="primary-button" type="submit">${escapeHTML(t("approve_send"))}</button></form>`;
  detail.innerHTML = `
    <div class="detail-header"><div><p class="eyebrow">${escapeHTML(item.claim_id)}</p><h2>${escapeHTML(statusLabel(item.status))}</h2></div><span class="claim-status ${statusClass(item.status)}">${escapeHTML(statusLabel(item.status))}</span></div>
    <p class="detail-description">${escapeHTML(item.description)}</p>
    <div class="detail-facts"><div><span>${escapeHTML(t("client_phone_label"))}</span><strong>${escapeHTML(item.owner_phone || "—")}</strong></div><div><span>${escapeHTML(t("policy_label"))}</span><strong>${escapeHTML(item.policy_id)}</strong></div><div><span>${escapeHTML(t("reported_date_label"))}</span><strong>${escapeHTML(item.incident_date)}</strong></div><div><span>${escapeHTML(t("declared_amount_label"))}</span><strong>${formatEuro(item.estimated_amount_eur)}</strong></div></div>
    <p class="detail-section-title">${escapeHTML(t("attachment_list"))}</p>
    ${(item.attachments || []).map((file, index) => `<div class="admin-file"><a href="/api/admin/claims/${encodeURIComponent(item.claim_id)}/files/${index}" target="_blank" rel="noopener">${escapeHTML(file.filename)}</a><small>${escapeHTML(file.type)} · ${(file.size_bytes / 1024).toFixed(0)} ${escapeHTML(t("file_size"))}</small></div>`).join("")}
    ${reasons}
    ${highlightPanel}
    <p class="detail-section-title">${escapeHTML(t("extracted_evidence"))} (${evidence.length})</p>
    ${evidence.length ? evidence.map((row) => `<div class="admin-file"><span><strong>${escapeHTML(row.evidence_id)}</strong><br>${escapeHTML(row.claim)}</span><small>${Math.round(row.confidence * 100)}%</small></div>`).join("") : `<small>${escapeHTML(t("no_evidence"))}</small>`}
    ${ragPanel}
    ${tracePanel}
    ${decisionPanel}
    ${finalPanel}
    <div class="admin-actions"><button class="primary" data-status="in_review">${escapeHTML(t("take_case"))}</button><button data-status="needs_human_review">${escapeHTML(t("request_review"))}</button><button data-status="awaiting_client_documents">${escapeHTML(t("request_docs"))}</button></div>`;
  detail.querySelectorAll("[data-status]").forEach((button) => button.addEventListener("click", () => updateClaimStatus(item.claim_id, button.dataset.status)));
  const reviewForm = $("#human-review-form");
  if (reviewForm) reviewForm.addEventListener("submit", (event) => submitHumanReview(event, item.claim_id));
  const completeCall = $("#complete-call");
  if (completeCall) completeCall.addEventListener("click", () => submitHumanReview(null, item.claim_id, "complete_call"));
}

async function loadAdminClaims() {
  try {
    const result = await api("/api/admin/claims");
    state.adminClaims = result.claims || [];
    renderAdminQueue();
    if (state.selectedAdminId) renderAdminDetail(state.adminClaims.find((item) => item.claim_id === state.selectedAdminId));
  } catch (error) { toast(`${t("queue_load_error")} : ${error.message}`); }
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
    toast(t("client_status_toast"));
  } catch (error) { toast(error.message); }
}

async function loadBenchmarkList() {
  try {
    const result = await api("/api/cases");
    state.benchmark = result.cases || [];
    $("#benchmark-select").innerHTML = state.benchmark.map((item) => `<option value="${escapeHTML(item.claim_id)}">${escapeHTML(item.claim_id)} · ${escapeHTML(incidentType(item.incident_type))}</option>`).join("");
    if (state.benchmark.length) await loadBenchmark(state.benchmark[0].claim_id);
  } catch (error) { toast(`Cas de référence indisponibles : ${error.message}`); }
}

async function loadBenchmark(claimId) {
  try {
    const data = await api(`/api/cases/${encodeURIComponent(claimId)}`);
    const reference = data.benchmark_reference || {};
    $("#benchmark-detail").innerHTML = `
      <div class="benchmark-card"><span>${escapeHTML(t("input_validation_label"))}</span><strong>${escapeHTML(t(data.validation.status))}</strong></div>
      <div class="benchmark-card"><span>${escapeHTML(t("evidence_test_label"))}</span><strong>${data.evidence_store.evidences.length}</strong></div>
      <div class="benchmark-card"><span>${escapeHTML(t("clause_test_label"))}</span><strong>${escapeHTML(t(reference.route))}</strong></div>
      <div class="benchmark-card"><span>${escapeHTML(t("reference_clause_label"))}</span><strong>${escapeHTML((reference.required_citations || []).join(", "))}</strong></div>
      <details class="benchmark-evidence"><summary>${escapeHTML(t("inspect_evidence_label"))}</summary><pre>${escapeHTML(JSON.stringify(data.evidence_store, null, 2))}</pre></details>`;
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
    $("#upload-file-names").textContent = names.length ? names.join(", ") : t("file_picker");
  });
  $("#refresh-admin").addEventListener("click", () => loadAdminClaims().then(() => toast(t("refresh"))));
  $("#refresh-complaints").addEventListener("click", loadAdminComplaints);
  $("#refresh-client").addEventListener("click", () => loadClientClaims().then(() => toast(t("refresh"))));
  $("#benchmark-select").addEventListener("change", (event) => loadBenchmark(event.target.value));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeClaimForm();
  });
});
