# Cahier des charges V2 — VeriClaim / NeuraX

## 1. Objet du projet

Construire un prototype local de traitement de sinistres automobiles capable de transformer un dossier entrant en décision explicable et vérifiable.

La version V2 corrige les ambiguïtés de la première version :

- le RAG doit distinguer clairement retrieval et génération LLM ;
- Ollama doit être intégré comme générateur contrôlé, sans devenir l'arbitre final ;
- un vrai fichier PDF doit être extrait et testé ;
- un fichier JSON Schema doit être validé par un validateur formel ;
- l'évaluation doit comporter un jeu indépendant des quatre cas de développement ;
- le dashboard doit exécuter le moteur et afficher ses résultats réels ;
- l'analyse image doit produire au moins une preuve sur une image raster si le checkpoint local est disponible ;
- VehiDE doit rester local et ne doit jamais être copié dans GitHub.

## 2. Périmètre cible

### 2.1 Périmètre obligatoire V2

1. Validation d'un dossier JSON.
2. Extraction d'un formulaire et d'un vrai PDF texte.
3. Construction d'un EvidenceStore validé par code et JSON Schema.
4. Retrieval de clauses contractuelles.
5. Génération d'une explication contractuelle par Ollama lorsque le service est disponible.
6. Validation stricte de la sortie Ollama : JSON, champs, clauses autorisées et preuves existantes.
7. Décision déterministe finale ou revue humaine.
8. Score de risque de fraude explicable.
9. Évaluation indépendante et métriques.
10. Dashboard branché sur le moteur réel.

### 2.2 Extension image obligatoire pour la démonstration si le temps le permet

Le projet doit préparer une vraie analyse JPG, PNG ou WebP. La démonstration image est considérée comme terminée uniquement si elle produit au moins une preuve structurée issue d'un checkpoint local.

Les SVG du dossier `data/sample-claim/` restent des illustrations. Ils ne doivent jamais être présentés comme des prédictions de vision.

### 2.3 Hors périmètre de la version V2

- déploiement cloud de production ;
- authentification réelle ;
- données personnelles ;
- envoi d'e-mails sans configuration SMTP ;
- audio et transcription ;
- entraînement complet de VehiDE si le temps ou le matériel ne le permettent pas.

Ces éléments peuvent être documentés comme extensions, mais ne doivent pas être annoncés comme terminés.

## 3. Règles de vérité pour la soutenance

Le projet doit employer les formulations suivantes :

| Formulation correcte | Formulation interdite si elle n'est pas démontrée |
| --- | --- |
| RAG contractuel local avec Ollama et citations contrôlées | RAG fiable sans préciser les contrôles |
| Score de risque de fraude heuristique | Modèle qui prouve la fraude |
| Analyse image locale avec checkpoint VehiDE | Modèle de vision entraîné si aucun checkpoint n'existe |
| Extraction d'un vrai PDF texte | Extraction PDF complète si aucun PDF réel n'est testé |
| Décision proposée puis validée par le code | LLM qui prend seul la décision |
| Revue humaine en cas d'incertitude | Automatisation de tous les dossiers |

## 4. Architecture cible

```text
Dossier JSON + PDF + image éventuelle
                    |
                    v
          Validation déterministe du code
                    |
                    v
       Orchestrateur déterministe Python
          /             |              \
         v              v               v
 Extracteur JSON   Extracteur PDF   Extracteur image
         \              |               /
          \             |              /
                 EvidenceStore
             validé par JSON Schema
                    |
          Retrieval des clauses pertinentes
                    |
                    v
       Ollama reçoit uniquement le contexte
       EvidenceStore + clauses récupérées
                    |
                    v
        Proposition JSON du raisonneur LLM
                    |
       Validation code + citations + règles
                    |
                    v
          Arbitre déterministe aveugle
                    |
          Décision ou revue humaine
                    |
                    v
             Dashboard intégré
```

### 4.1 Frontière de sécurité LLM

Ollama ne reçoit jamais directement les fichiers bruts. Il reçoit uniquement :

- les preuves structurées validées ;
- les clauses récupérées ;
- les identifiants autorisés ;
- les règles de sortie JSON.

Ollama ne peut pas :

- choisir les étapes du pipeline ;
- inventer une preuve ;
- inventer une clause ;
- remplacer la validation JSON Schema ;
- remplacer l'arbitre déterministe ;
- transformer un score élevé en preuve de fraude.

## 5. Exigences fonctionnelles

### F-01 — Chargement et validation du dossier

Le système doit vérifier :

- `claim_id` ;
- `policy_id` ;
- date valide ;
- type d'incident ;
- montant positif et fini ;
- correspondance entre sinistre et police ;
- chemins de pièces joints confinés au dossier autorisé.

Une erreur doit rester observable dans le résultat et ne doit pas supprimer silencieusement le dossier.

### F-02 — Extraction du formulaire JSON

L'extracteur doit produire des preuves `form` pour :

- date du sinistre ;
- type d'incident ;
- description ;
- montant déclaré.

Chaque preuve doit contenir un `evidence_id`, une source, un texte, des attributs et une confiance.

### F-03 — Extraction d'un vrai PDF

Le dépôt doit contenir un petit PDF synthétique texte, par exemple `tests/fixtures/repair-estimate.pdf`, ne contenant aucune donnée réelle.

Le test doit vérifier l'extraction de :

- montant du devis ;
- date du devis ;
- zone réparée.

Le comportement suivant doit être documenté et testé :

- PDF texte lisible : extraction réussie ;
- PDF vide ou illisible : `low_quality` ou `extraction_failed` ;
- PDF scanné sans couche texte : revue humaine ou erreur observable ;
- document absent : revue humaine.

Le fichier texte `repair-estimate.txt` reste un fixture de compatibilité, mais il ne suffit plus à lui seul pour déclarer le parcours PDF terminé.

### F-04 — Analyse image locale

L'extracteur image doit accepter JPG, JPEG, PNG et WebP lorsqu'un checkpoint local est fourni.

Chaque détection doit produire au minimum :

```json
{
  "evidence_id": "ev-image-1-1",
  "source_type": "image",
  "source_ref": "damage.jpg",
  "claim": "The image model detected ...",
  "confidence": 0.87,
  "attributes": {
    "damage_label": "...",
    "bounding_box_xyxy": [0, 0, 0, 0],
    "model": "..."
  }
}
```

Sans checkpoint, le système doit retourner `model_unavailable` et envoyer le dossier en revue humaine. Il ne doit jamais produire une fausse détection.

### F-05 — EvidenceStore et JSON Schema

Les sorties doivent être validées deux fois :

1. par les validations métier Python ;
2. par un validateur JSON Schema, par exemple `jsonschema.Draft202012Validator`.

Les schémas suivants doivent être utilisés par les tests :

- `contracts/claim-case.schema.json` ;
- `contracts/evidence-store.schema.json` ;
- `contracts/decision.schema.json` ;
- `contracts/human-review.schema.json`.

Une sortie contenant un champ obligatoire absent, une confiance hors intervalle ou un type incorrect doit être rejetée.

### F-06 — Retrieval contractuel

Le retrieval doit :

- charger le contrat fourni ;
- découper les clauses avec leurs identifiants ;
- récupérer les clauses pertinentes à partir des preuves structurées ;
- gérer les négations ;
- conserver le texte et la référence de chaque clause ;
- ne jamais sélectionner une clause inexistante.

Le retrieval peut rester déterministe. La génération LLM intervient après cette étape.

### F-07 — RAG LLM avec Ollama

Le service Ollama doit être configurable par environnement :

```text
VERICLAIM_OLLAMA_URL=http://127.0.0.1:11434
VERICLAIM_OLLAMA_MODEL=<modele-local>
VERICLAIM_LLM_TIMEOUT=30
```

Le client Ollama doit :

- vérifier la disponibilité du service ;
- envoyer un prompt contenant uniquement l'EvidenceStore et les clauses récupérées ;
- demander une sortie JSON stricte ;
- refuser les réponses non JSON ;
- refuser les identifiants de preuve inconnus ;
- refuser les clauses non récupérées ;
- journaliser le statut `available`, `timeout`, `invalid_output` ou `unavailable`.

Format minimal de la proposition LLM :

```json
{
  "decision": "covered|not_covered|undetermined",
  "route": "automatic|human_review|fraud_review",
  "evidence_ids": ["ev-form-incident-date"],
  "contract_clauses": ["C-01"],
  "explanation": "...",
  "confidence": 0.0
}
```

Le code recalcule et valide la décision finale. En cas d'indisponibilité d'Ollama, le pipeline garde une sortie déterministe clairement marquée `llm_unavailable`; il ne fabrique pas une réponse LLM.

### F-08 — Fraude et cohérence

Le score reste un score de risque explicable. Les signaux minimum sont :

- `missing_document` ;
- `date_inconsistency` ;
- `amount_inconsistency` ;
- `unsupported_or_ambiguous_type`.

Le système doit afficher les signaux utilisés et orienter les cas à risque vers l'humain.

### F-09 — Décision et revue humaine

La décision finale doit être l'une des valeurs :

- `covered` ;
- `not_covered` ;
- `undetermined`.

Les routes sont :

- `automatic` ;
- `human_review` ;
- `fraud_review`.

Une décision automatique n'est affichée au client qu'après approbation humaine dans le portail.

### F-10 — Dashboard réellement intégré

Le dashboard doit appeler le pipeline réel pour les quatre cas de référence. Il doit afficher :

- résultat attendu ;
- résultat calculé ;
- statut `pass` ou `fail` ;
- EvidenceStore ;
- clauses et citations ;
- score fraude ;
- statut Ollama ;
- statut du modèle image ;
- erreurs de schéma et d'extraction.

Une valeur de référence statique ne doit pas être présentée comme une décision produite par le moteur. Le statut attendu après intégration est `decision_engine.status = integrated`.

## 6. Évaluation indépendante

Le dépôt doit séparer :

- les quatre cas publics utilisés pour le développement ;
- un jeu de validation perturbé non utilisé pour modifier les règles ;
- les résultats mesurés.

Le jeu indépendant doit contenir au minimum :

- une date modifiée ;
- un montant modifié ;
- une pièce manquante ;
- un document vide ;
- un JSON invalide ;
- un type non pris en charge ;
- une citation inventée ;
- une image sans checkpoint.

Métriques obligatoires :

- exactitude des décisions sur les cas publics ;
- exactitude du routage ;
- taux de citations valides ;
- taux de sorties rejetées correctement ;
- précision, rappel et F1 de la fraude si des labels sont disponibles ;
- exact match des champs PDF ;
- latence moyenne et p95 ;
- taux d'indisponibilité Ollama ;
- taux de revue humaine.

Les résultats doivent être écrits dans un fichier reproductible, par exemple `results/evaluation.json`, avec la commande utilisée et l'environnement.

## 7. Tests d'acceptation

### A-01 — Cas normal

Entrée : `CLM-SYN-001`.

Résultat : `covered`, route automatique, C-01/C-05, franchise appliquée et citations valides.

### A-02 — Document manquant

Entrée : `CLM-SYN-002`.

Résultat : revue humaine, C-03, action `request_document`.

### A-03 — Contradictions

Entrée : `CLM-SYN-003`.

Résultat : revue fraude, signaux date/montant, C-04, aucune accusation automatique.

### A-04 — Non-couverture

Entrée : `CLM-SYN-004`.

Résultat : `not_covered`, C-02, risque faible.

### A-05 — RAG LLM disponible

Ollama répond avec un JSON valide. Le système conserve les citations autorisées et affiche le statut LLM.

### A-06 — RAG LLM indisponible

Le service est arrêté. Le système affiche `llm_unavailable` et utilise le fallback déterministe sans erreur silencieuse.

### A-07 — Sortie LLM invalide

Une réponse JSON mal formée ou citant `C-99` est rejetée.

### A-08 — PDF réel

Le PDF synthétique texte produit les trois champs attendus dans l'EvidenceStore.

### A-09 — Image réelle

Une image JPG/PNG/WebP et un checkpoint local produisent au moins une preuve image, sinon le dossier est envoyé en revue humaine.

### A-10 — Dashboard

Les quatre cas sont calculés par le moteur réel et affichés avec leurs résultats et leur statut pass/fail.

## 8. Plan de réalisation pour deux développeurs

### Développeur A — Entrées, PDF, image et contrats

1. Ajouter le fixture PDF synthétique.
2. Tester l'extraction PDF réelle avec `pypdf`.
3. Ajouter le validateur JSON Schema.
4. Ajouter les tests de schéma invalides.
5. Préparer l'image raster et le parcours checkpoint.
6. Tester `model_unavailable`, `no_damage_detected` et `extracted`.

### Développeur B — Ollama, arbitrage, dashboard et évaluation

1. Implémenter le client Ollama local.
2. Créer le prompt RAG contractuel.
3. Valider la sortie LLM et les citations.
4. Conserver l'arbitre déterministe comme autorité finale.
5. Brancher le dashboard sur les résultats calculés.
6. Ajouter le jeu indépendant et le script de métriques.

### Intégration commune

Les deux développeurs doivent partager uniquement les contrats JSON et lancer ensemble :

```bash
python3 -m unittest discover -s tests -v
python3 -m vericlaim CLM-SYN-001
python3 -m vericlaim.web
```

## 9. Livrables attendus

- code du pipeline ;
- client Ollama avec fallback explicite ;
- fixture PDF synthétique ;
- validateur JSON Schema ;
- EvidenceStore et décisions conformes aux contrats ;
- tests de régression et tests LLM simulés ;
- jeu indépendant décrit et résultats ;
- dashboard branché sur le moteur réel ;
- rapport de métriques ;
- présentation avec limites honnêtes ;
- instructions VehiDE sans images ni poids dans GitHub.

## 10. Définition de terminé

Le projet V2 est terminé uniquement lorsque :

- Ollama a été appelé au moins une fois ou son indisponibilité a été testée explicitement ;
- une sortie LLM invalide est rejetée ;
- un vrai PDF texte est extrait ;
- les quatre JSON Schemas sont validés par une bibliothèque formelle ;
- le jeu indépendant est exécuté ;
- le dashboard affiche les résultats réels du moteur ;
- une image raster produit une preuve avec un checkpoint, ou la limitation est déclarée sans ambiguïté ;
- les citations restent valides dans tous les résultats acceptés ;
- aucun dataset, poids ou secret ne se trouve dans GitHub ;
- le lien de la branche ou de la Pull Request remis au jury pointe vers le code effectivement testé.
