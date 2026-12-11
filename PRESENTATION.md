# Plan de présentation NeuraX / VeriClaim

Durée cible : **6 à 7 minutes**.

## Message principal

NeuraX ne remplace pas le gestionnaire. Il transforme un dossier automobile en décision vérifiable : chaque conclusion s'appuie sur une preuve structurée, une clause du contrat et une règle explicable.

## Déroulé conseillé

### 0:00–0:45 — Problème

Présenter le problème : un sinistre mélange formulaire, devis, police et parfois images. Une décision rapide ne doit pas devenir une décision opaque.

Phrase à dire :

> Notre objectif est de réduire le temps de tri tout en conservant la possibilité de vérifier chaque conclusion.

### 0:45–1:30 — Architecture

Montrer le flux :

```text
Formulaire + document
        ↓
Validation et extraction
        ↓
EvidenceStore
        ↓
RAG contractuel + fraude + cohérence
        ↓
Décision automatique ou revue humaine
```

Préciser que le coordinateur et les règles critiques sont du code déterministe. L'arbitre ne reçoit pas les pièces brutes.

### 1:30–3:00 — Cas normal

Lancer :

```bash
python3 -m vericlaim CLM-SYN-001
```

Montrer :

- `covered` ;
- route `automatic` ;
- risque `0.12` ;
- clauses C-01 et C-05 ;
- devis 1850 € ;
- franchise 300 € ;
- montant éligible 1550 € ;
- `evidence_id` du formulaire et du devis.

Dans le portail, ouvrir le même dossier côté gestionnaire et montrer que la recommandation automatique reste soumise à validation humaine.

### 3:00–4:15 — Cas ambigu et fraude

Lancer ou sélectionner :

```bash
python3 -m vericlaim CLM-SYN-002
python3 -m vericlaim CLM-SYN-003
```

Expliquer :

- `CLM-SYN-002` : document manquant, C-03, demande de pièce ;
- `CLM-SYN-003` : dates et montants contradictoires, score 0,82, route `fraud_review` ;
- un score élevé est un signal de revue, pas une preuve de fraude.

### 4:15–5:00 — Cas non couvert et robustesse

Montrer :

```bash
python3 -m vericlaim CLM-SYN-004
```

Résultat : `not_covered`, route automatique, C-02.

Mentionner le test de perturbation : JSON invalide, document absent, document vide et type non géré sont conservés comme états observables et ne deviennent pas des décisions inventées.

### 5:00–5:45 — Traçabilité et mesures

Afficher `RESULTS_REPORT.md` :

- 4/4 décisions de référence conformes ;
- 21/21 tests passants ;
- citations invalides rejetées ;
- moyenne locale 56,56 ms sur 20 exécutions ;
- EvidenceStore et schémas JSON présents.

### 5:45–6:30 — Limites et suite

Dire clairement :

- Ollama est une extension possible pour reformuler une explication, pas pour décider ;
- VehiDE et l'analyse photo réelle nécessitent un dataset et un checkpoint locaux ;
- le prototype actuel privilégie une chaîne reproductible et traçable ;
- SMTP, stockage cloud et authentification de production restent hors périmètre de la démonstration locale.

## Questions probables du jury

### Quelle partie est déterministe ?

La validation, la normalisation, le calcul de cohérence, le score de fraude, la recherche de clauses, la validation des citations et la décision finale.

### Pourquoi pas de LLM ?

Le niveau demandé est réalisable sans LLM. Un LLM pourrait reformuler une explication, mais il ne doit pas contourner les validations ou inventer des citations.

### Comment empêchez-vous une citation inventée ?

`Decision.validate()` vérifie que chaque `evidence_id` et chaque clause existent dans l'EvidenceStore validé. Sinon la sortie est rejetée avec `citation_invalid`.

### Quand envoyez-vous au gestionnaire ?

Lorsqu'une pièce manque, qu'une contradiction est détectée, qu'un type n'est pas traité automatiquement ou qu'une citation ne peut pas être validée.
