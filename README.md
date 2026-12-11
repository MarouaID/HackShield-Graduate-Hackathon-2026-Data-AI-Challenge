# VeriClaim / NeuraX

VeriClaim est un prototype local de tri et d'arbitrage de sinistres
automobiles. Il transforme un formulaire et un devis PDF en dossier de
décision vérifiable : preuves structurées, clauses contractuelles, score de
risque et orientation vers un gestionnaire.

## Périmètre de la démonstration

Le parcours actif utilise deux modalités :

1. un formulaire structuré ;
2. un PDF de devis avec texte sélectionnable.

Le parcours image et le dataset VehiDE restent hors de la démonstration
principale. Les images du dépôt sont des illustrations, pas des prédictions
d'un modèle de vision.

Le système combine :

```text
Formulaire + PDF
        ↓
Validation et extraction
        ↓
EvidenceStore
        ↓
Retrieval contractuel avec citations
        ↓
Explication Ollama optionnelle
        ↓
Règles métier Python
        ↓
Décision ou revue humaine
```

Ollama explique le dossier lorsqu'il est activé. Il ne prend pas la décision
finale et ne remplace pas la validation des preuves.

## Démarrage rapide

Depuis la racine du dépôt :

```bash
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 scripts/evaluate.py
python3 -m vericlaim CLM-SYN-001
```

Les quatre cas synthétiques sont disponibles avec les identifiants
`CLM-SYN-001` à `CLM-SYN-004`.

### Guide de lancement (Windows PowerShell)

Ouvrez le dépôt dans VS Code, puis ouvrez un terminal PowerShell à sa racine.
Créez l'environnement local et installez les dépendances :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Pour exécuter les tests, calculer les résultats des quatre cas, puis lancer un
cas seul :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/evaluate.py
.\.venv\Scripts\python.exe -m vericlaim CLM-SYN-001
```

Pour démarrer l'application Web, laissez le terminal serveur ouvert :

```powershell
.\.venv\Scripts\python.exe -m vericlaim.web
```

Ouvrez ensuite `http://127.0.0.1:8000` dans le navigateur. Connectez-vous
avec le compte client `client@neurax.demo` / `client-demo` ou le compte
gestionnaire `admin@neurax.demo` / `admin-demo`. Dans l'espace client, créez un
dossier et téléversez les pièces synthétiques de `demo/`. Le gestionnaire peut
ensuite examiner les preuves, la recommandation et les citations dans sa file.
Arrêtez le serveur avec `Ctrl+C`.

Les commandes ci-dessus n'ont besoin que de Python et des dépendances du projet.
Ollama est facultatif et sert uniquement à générer une explication RAG locale.

Pour lancer le portail :

```bash
python3 -m vericlaim.web
```

Puis ouvrir `http://127.0.0.1:8000`.

Comptes locaux de démonstration :

```text
Client       client@neurax.demo / client-demo
Gestionnaire admin@neurax.demo  / admin-demo
```

### Communication par téléphone

Le portail ne propose pas d'envoi par email. Le gestionnaire approuve le résultat,
puis consigne l'appel téléphonique ; le client suit le statut dans son espace.
Le formulaire demande un numéro de contact fictif pour que le gestionnaire
puisse effectuer l'appel ; ce champ reste séparé des preuves transmises au
pipeline. Le numéro de support affiché se configure avec `VERICLAIM_SUPPORT_PHONE`
dans un fichier `.env` local. Créez-le avec `Copy-Item .env.example .env`, puis
utilisez uniquement le numéro de démonstration autorisé par l'équipe ; ne le
présentez pas comme un numéro officiel AXA. N'utilisez aucune donnée de contact
réelle dans la démonstration.

## Ollama local

Ollama est optionnel pour exécuter les règles critiques, mais il permet de
générer une explication RAG structurée avec citations :

```bash
ollama serve
ollama pull qwen2.5:3b
export VERICLAIM_OLLAMA_ENABLED=true
export VERICLAIM_OLLAMA_MODEL=qwen2.5:3b
python3 -m vericlaim CLM-SYN-001
```

Sans Ollama, le pipeline reste exécutable en mode déterministe. Si Ollama
retourne un JSON invalide ou une citation inconnue, la sortie est rejetée ou
remplacée par un fallback observable.

## Résultats et démonstration

Le rapport détaillé se trouve dans
[`RESULTS_REPORT.md`](RESULTS_REPORT.md). Il contient :

- les résultats des quatre cas de référence ;
- les 25 tests automatisés ;
- le parcours manuel client → gestionnaire avec PDF réel ;
- l'explication des scores de confiance affichés ;
- les limites, la latence et les conditions de reproductibilité.

Le rapport de soumission est disponible en PDF dans
[`report/Rapport_NeuraX_VeriClaim.pdf`](report/Rapport_NeuraX_VeriClaim.pdf),
avec sa source LaTeX dans [`report/main.tex`](report/main.tex).

Les fichiers partagés pour la démonstration sont regroupés dans [`demo/`](demo/) :
la vidéo, le rapport PDF et sa source LaTeX, ainsi que deux devis PDF synthétiques
pour vérifier une extraction cohérente et une extraction contradictoire.

Un exemple de décision est disponible dans
[`results/example-decision.json`](results/example-decision.json).

## Documentation officielle du sujet

Ces fichiers proviennent du kit initial du hackathon :

- [`BRIEF.md`](BRIEF.md) : mission et niveaux d'ambition ;
- [`ARCHITECTURE.md`](ARCHITECTURE.md) : architecture de référence ;
- [`COLLABORATION.md`](COLLABORATION.md) : workflow Git et branches ;
- [`DATASETS.md`](DATASETS.md) : données autorisées et confidentialité ;
- [`EVALUATION.md`](EVALUATION.md) : grille de notation ;
- [`EVALUATOR_GUIDE.md`](EVALUATOR_GUIDE.md) : protocole du jury ;
- [`RESULTS_EXPECTATIONS.md`](RESULTS_EXPECTATIONS.md) : résultats et métriques attendus ;
- [`SUBMISSION.md`](SUBMISSION.md) : checklist de rendu.

Les contrats JSON sont dans `contracts/`. Les cas synthétiques, les polices
et le contrat sont dans `data/synthetic-dataset/`.

## Principes de sécurité et de traçabilité

- Les données de démonstration sont synthétiques.
- Le formulaire et le PDF alimentent l'`EvidenceStore` validé.
- L'arbitre et les règles de décision n'utilisent pas les pièces brutes.
- Toute citation doit pointer vers une preuve ou une clause existante.
- Une sortie invalide devient une erreur observable.
- Les secrets et les dossiers locaux de démonstration restent hors de Git.

## Limites connues

- Les PDF scannés sans couche texte nécessitent de l'OCR, non inclus dans ce prototype.
- Le retrieval contractuel est lexical et déterministe ; aucune base vectorielle n'est requise pour le petit contrat synthétique.
- Le score de fraude est une heuristique explicable, pas une preuve de fraude ni un modèle statistique entraîné.
- La confiance des preuves est heuristique et ne constitue pas une probabilité calibrée.
- La communication du résultat se fait par téléphone et doit être consignée par un gestionnaire ; le stockage cloud et l'authentification de production restent hors périmètre.

Le prototype est destiné à une démonstration locale sur données synthétiques,
pas à traiter de vrais dossiers d'assurance.
