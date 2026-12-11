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

## Lancer un dossier de démonstration

```bash
python3 -m vericlaim.cli \
  --claim data/sample-claim/claim.json \
  --contract data/synthetic-dataset/contracts/auto-policy-synthetic.md
```

## Lancer un cas synthétique

```bash
python3 -m vericlaim.cli \
  --claim data/synthetic-dataset/claims.json \
  --claim-id CLM-SYN-001 \
  --policies data/synthetic-dataset/policies.json \
  --contract data/synthetic-dataset/contracts/auto-policy-synthetic.md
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
