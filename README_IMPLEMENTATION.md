# VeriClaim MVP — première implémentation

Cette première base implémente le contrat d'échange défini pour le niveau intermédiaire :

- chargement et normalisation de `claim.json` et `claims.json` ;
- extraction déterministe du formulaire JSON ;
- extraction du document texte simulant un PDF ;
- EvidenceStore validé avec les mêmes contraintes que le schéma officiel ;
- recherche simple des clauses `C-01` à `C-05` ;
- audit de cohérence et score de fraude explicable ;
- décision automatique, revue humaine ou revue fraude ;
- rejet d'une citation inexistante.

Le code utilise uniquement la bibliothèque standard Python pour rester exécutable immédiatement. La lecture d'un vrai PDF avec l'extension `.pdf` utilisera `pypdf` lorsqu'il sera installé ; le fichier fourni par le dépôt (`repair-estimate.txt`) fonctionne déjà comme document de démonstration.

## Lancer les tests

```bash
python3 -m unittest discover -s tests -v
```

## Lancer le pipeline complet

```bash
python3 -m vericlaim CLM-SYN-001
```

La commande complète utilise les chemins synthétiques par défaut. Pour choisir explicitement les fichiers :

```bash
python3 -m vericlaim.cli \
  --claim data/synthetic-dataset/claims.json \
  --claim-id CLM-SYN-001 \
  --policies data/synthetic-dataset/policies.json \
  --contract data/synthetic-dataset/contracts/auto-policy-synthetic.md
```

Pour exécuter seulement la validation et l'extraction de Person A :

```bash
python3 -m vericlaim CLM-SYN-001 --intake-only
```

Le pipeline ne transmet jamais les pièces brutes à l'arbitre : la décision est construite à partir de l'EvidenceStore et des clauses récupérées.

## Frontière entre Person A et Person B

Les extracteurs de Person A peuvent utiliser des noms spécifiques à leur source :

- `estimated_amount_eur` pour le formulaire ;
- `repair_estimate_amount_eur` pour le devis ;
- `repair_zone` pour la zone du devis.

Avant l'analyse de Person B, `vericlaim.person_b.adapter` normalise ces attributs vers le contrat commun :

- `amount_eur` pour tout montant exploitable ;
- `zone` pour la zone réparée.

Le champ d'entrée `estimated_amount_eur` reste inchangé dans `ClaimCase`. La normalisation concerne uniquement les attributs des objets `Evidence` qui entrent dans l'EvidenceStore.

## Revue humaine

Les dossiers qui ne doivent pas être décidés automatiquement retournent aussi un `HumanReviewCase` :

- `CLM-SYN-002` crée une revue `human_review` avec l'action `request_document` ;
- `CLM-SYN-003` crée une revue `fraud_review` avec les actions `review_contradictions` et `request_clarification`.

Le cas commence avec l'état `open`. Une interface future pourra le faire évoluer vers `in_progress` puis `resolved`.
