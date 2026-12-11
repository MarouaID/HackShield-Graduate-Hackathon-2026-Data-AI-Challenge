# Rapport de résultats VeriClaim / NeuraX

## Périmètre

Ce rapport décrit la version de la branche `BRANCH_NeuraX` après intégration de la correction du cas `bris_de_glace`. Le prototype couvre le niveau intermédiaire recommandé : formulaire + document texte/PDF, EvidenceStore, RAG contractuel avec citations, score de fraude explicable et revue humaine.

Le coordinateur, les règles métier, la validation des schémas et l'arbitre sont déterministes. Aucun LLM ou service cloud n'est requis pour exécuter la démonstration.

## Protocole reproductible

Depuis la racine du dépôt :

```bash
python3 -m unittest discover -s tests -v
python3 -m vericlaim CLM-SYN-001
python3 -m vericlaim CLM-SYN-002
python3 -m vericlaim CLM-SYN-003
python3 -m vericlaim CLM-SYN-004
python3 -m vericlaim CLM-SYN-001 --intake-only
```

## Résultats du jeu de référence

| Cas | Décision | Route | Score fraude | Clauses | Résultat attendu |
| --- | --- | --- | ---: | --- | --- |
| `CLM-SYN-001` | `covered` | `automatic` | 0,12 | C-01, C-05 | Conforme |
| `CLM-SYN-002` | `undetermined` | `human_review` | 0,32 | C-03 | Conforme |
| `CLM-SYN-003` | `undetermined` | `fraud_review` | 0,82 | C-01, C-04 | Conforme |
| `CLM-SYN-004` | `not_covered` | `automatic` | 0,12 | C-02 | Conforme |

Résultat : **4/4 décisions conformes**.

## Tests automatisés

Résultat final : **21/21 tests réussis**.

Les 19 tests initiaux couvrent l'ingestion, la normalisation, le portail, le RAG, la fraude, les citations, les erreurs et les quatre cas de référence. Les deux tests supplémentaires reproduisent le défaut observé dans le pipeline et dans le portail avec `bris_de_glace`.

La correction garantit qu'un type non traité automatiquement récupère C-03 avant que la décision humaine soit validée. Le système produit alors une abstention traçable au lieu de `citation_invalid`.

Le test `test_invalid_citation_is_rejected` confirme qu'une citation inexistante est rejetée explicitement.

## Latence locale

Mesure effectuée sur 5 exécutions par cas, soit 20 exécutions, avec démarrage du processus Python inclus :

| Cas | Moyenne |
| --- | ---: |
| `CLM-SYN-001` | 59,84 ms |
| `CLM-SYN-002` | 55,63 ms |
| `CLM-SYN-003` | 56,10 ms |
| `CLM-SYN-004` | 54,67 ms |
| **Moyenne globale** | **56,56 ms** |

Maximum observé : **72,91 ms**. Ces chiffres sont des mesures locales sur données synthétiques et ne représentent pas une capacité de production.

## Vérification du portail

Les contrôles manuels effectués sur le portail local sont :

- connexion client avec `client@neurax.demo` ;
- connexion gestionnaire avec `admin@neurax.demo` ;
- création et affichage d'un dossier cohérent ;
- affichage des preuves et des clauses C-01/C-05 ;
- recommandation `Couvert · Automatique` ;
- validation humaine de la recommandation ;
- affichage des quatre cas dans le sélecteur de référence ;
- interface française, anglaise et arabe ;
- affichage du cas de revue humaine et du cas de revue fraude.

L'e-mail est marqué `not_configured` en l'absence de paramètres SMTP. La décision reste enregistrée et l'interface propose une nouvelle tentative.

## Limites connues

- Ollama n'est pas intégré : il est optionnel dans le cahier des charges et ne doit pas décider des règles critiques.
- VehiDE n'est pas téléchargé et aucun checkpoint de vision n'est fourni. Les SVG de démonstration sont signalés comme non analysés par un modèle photo.
- Les données et les pièces sont synthétiques et stockées localement.
- Le score de fraude est une heuristique explicable, pas une preuve de fraude.
- L'envoi réel d'e-mails nécessite une configuration SMTP locale.
- Les performances mesurées ne couvrent pas une charge multi-utilisateur ou un déploiement cloud.

## Coût et reproductibilité

Le parcours démontré n'utilise ni API payante ni service cloud : le coût externe est donc nul pour cette version. Les dépendances obligatoires sont limitées à `pypdf`; les dépendances de vision sont optionnelles.
