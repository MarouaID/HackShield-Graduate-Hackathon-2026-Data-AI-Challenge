# VeriClaim Hackathon

VeriClaim est un prototype de tri et d'arbitrage de sinistres d'assurance. Le systeme recoit un dossier de sinistre automobile et produit une decision traceable, un score de risque de fraude et un projet de lettre.

Ce depot est le kit de depart des equipes. Il contient le sujet, le perimetre recommande, les contrats d'echange, un dossier de demonstration et la grille d'evaluation.

## Demarrage rapide

1. Lire [BRIEF.md](BRIEF.md), puis choisir un niveau d'ambition.
2. Prendre connaissance du contrat [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json).
3. Executer la chaine sur [data/sample-claim](data/sample-claim/).
4. Mesurer le resultat avec [EVALUATION.md](EVALUATION.md).
5. Pour noter les equipes, suivre [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md).
6. Completer [SUBMISSION.md](SUBMISSION.md) avant la soutenance.
7. Pour le workflow des branches et les acces directs, suivre [COLLABORATION.md](COLLABORATION.md).
8. Pour les resultats et metriques a fournir, suivre [RESULTS_EXPECTATIONS.md](RESULTS_EXPECTATIONS.md).

### Partie A : charger un sinistre et extraire ses preuves

Depuis la racine du depot, installer les dependances et lancer un des quatre cas :

```powershell
python -m pip install -r requirements.txt
python -m vericlaim CLM-SYN-001
```

Le resultat JSON contient la validation du dossier, la police chargee et les preuves extraites du formulaire et du devis. Pour executer les quatre cas, remplacer l'identifiant par `CLM-SYN-002`, `CLM-SYN-003` ou `CLM-SYN-004`. Un dossier invalide affiche son etat et ses erreurs au lieu de les masquer.

#### Analyse photo locale avec VehiDE (optionnelle)

L'analyse photo exige les photos/annotations VehiDE telechargees localement et un checkpoint entraine. Les SVG de demonstration ne sont pas des photos et ne sont pas presentes comme des predictions du modele.

```powershell
python -m pip install -r requirements-vision.txt
python -m vericlaim.person_a.prepare_vehide
python -m vericlaim.person_a.train_vehide --epochs 20
python -m vericlaim CLM-SYN-001 --image-model runs/vehide/damage-segmentation/weights/best.pt
```

Les images preparees, poids du modele et sorties d'entrainement restent locaux et sont exclus de Git. Le temps d'entrainement depend fortement de l'ordinateur; en l'absence de checkpoint, les autres extractions restent utilisables et l'etat d'analyse photo explique pourquoi elle a ete ignoree.

### Portails client et gestionnaire (démo locale)

Le serveur utilise la bibliothèque standard Python. La page de connexion est le premier écran et redirige selon le rôle. Comptes de démonstration : `client@neurax.demo` / `client-demo` et `admin@neurax.demo` / `admin-demo`.

```powershell
python -m vericlaim.web
```

Ouvrir ensuite `http://127.0.0.1:8000`. Le client peut déclarer un sinistre, joindre des photos/documents et suivre l'état. La partie A valide le formulaire et les pièces, extrait les preuves formulaire/devis et tente l'analyse photo si un modèle local est configuré. Le gestionnaire voit les résultats et les erreurs dans sa file; une pièce manquante, une extraction impossible ou une image non analysée envoie le dossier en revue humaine. Les pièces sont stockées dans `data/local-demo/` et les soumissions dans `.local-demo/`, tous deux exclus de Git.

Cette authentification est réservée à la démonstration locale; n'utilise aucune donnée réelle. Le RAG, le score de fraude, l'arbitre et la décision finale de la partie B ne sont pas branchés : un dossier `ready_for_admin` signifie que l'extraction de la partie A est prête pour le gestionnaire, pas qu'une décision d'assurance a été calculée. Les noms internes `estimated_amount_eur` et `repair_estimate_amount_eur` deviennent `amount_eur`, et `repair_zone` devient `zone`, avant la création des objets Evidence. Utiliser `Ctrl+C` dans le terminal pour arrêter le serveur.

## Travail demande aux equipes

Construire un prototype qui transforme un dossier de sinistre automobile en decision exploitable et verifiable.

Le prototype doit au minimum :

- recevoir et valider un dossier de sinistre ;
- analyser au moins deux modalites, par exemple formulaire + image ou formulaire + document ;
- produire des conclusions structurees dans l'EvidenceStore ;
- rechercher les clauses pertinentes du contrat et citer les preuves utilisees ;
- calculer un score de risque de fraude avec des signaux explicables ;
- prendre une decision ou orienter le dossier vers une revue humaine ;
- gerer au moins un fichier manquant, une information contradictoire ou une sortie invalide ;
- fournir une demonstration, des tests et des mesures ;
- documenter les choix techniques, les limites, la latence et le cout estime.

Les equipes peuvent choisir le niveau de base, intermediaire ou avance decrit dans [BRIEF.md](BRIEF.md). Elles doivent privilegier une chaine complete et mesuree plutot qu'une couverture superficielle de toutes les modalites.

## Dataset principal recommande

Le projet recommande **VehiDE** pour l'analyse des dommages automobiles. Il contient environ 13 945 photos haute resolution et plus de 32 000 instances annotees. La page du dataset indique une licence Apache 2.0. Les instructions de telechargement reproductibles sont dans [data/vehide/README.md](data/vehide/README.md).

Les images ne sont pas incluses dans GitHub en raison de leur taille ; chaque equipe les telecharge localement.

Le pack de cas synthetiques inclut aussi des declarations, polices, clauses de contrat et resultats attendus pour tester le flux complet : [data/synthetic-dataset/README.md](data/synthetic-dataset/README.md).



## Principes non negociables

- Les donnees de demonstration sont synthetiques : ne jamais deposer de donnees personnelles reelles.
- L'arbitre ne lit que l'EvidenceStore, jamais les pieces brutes.
- Toute affirmation de decision doit citer un `evidence_id` existant.
- Une sortie invalide doit etre rejetee explicitement et rester observable.
- Les secrets restent dans un fichier `.env` local et ne sont jamais commites.

## Structure

```text
BRIEF.md                 Sujet et objectifs
ARCHITECTURE.md          Architecture cible et flux de demo
DATASETS.md              Donnees autorisees et regles de confidentialite
EVALUATION.md            Mesures et grille de notation
SUBMISSION.md            Checklist de rendu des equipes
EVALUATOR_GUIDE.md       Procedure de notation commune
contracts/               Contrats JSON de l'interface entre agents
data/sample-claim/       Dossier synthetique de demonstration
data/synthetic-dataset/  Cas, polices et contrat synthetiques
data/vehide/             Instructions pour le dataset image principal
```

## Services optionnels

Une implementation locale est acceptable. Les services suivants sont facultatifs : un fournisseur LLM, Supabase pour la persistance et Langfuse pour la tracabilite. Les equipes doivent documenter leurs choix et les limites de leur prototype.

## Licence des donnees

Chaque equipe doit verifier la licence des jeux de donnees externes utilises et l'indiquer dans sa presentation. Le dossier `data/sample-claim` est synthetique et fourni uniquement pour la demonstration.
