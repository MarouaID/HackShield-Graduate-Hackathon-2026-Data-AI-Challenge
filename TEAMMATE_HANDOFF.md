# Résumé de passation — branche BRANCH_NeuraX

## État actuel

La branche contient le pipeline intégré Person A + Person B et le portail NeuraX. Le cas normal, les quatre cas synthétiques, la revue humaine, le RAG contractuel, les citations et le score de fraude sont opérationnels.

## Travail effectué dans cette session

- correction du fallback RAG pour les types d'incident non pris en charge, notamment `bris_de_glace` ;
- ajout du test `test_unsupported_incident_type_retrieves_human_review_clause` ;
- suite complète : **21/21 tests réussis** ;
- vérification des quatre cas : **4/4 conformes** ;
- mesure : **56,56 ms** de moyenne sur 20 exécutions ;
- contrôle du portail client et gestionnaire ;
- contrôle FR/EN/AR et sélecteur des cas de référence ;
- ajout de `RESULTS_REPORT.md` et `PRESENTATION.md` ;
- mise à jour de la checklist de rendu.

## Commandes importantes

```bash
python3 -m unittest discover -s tests -v
python3 -m vericlaim CLM-SYN-001
python3 -m vericlaim CLM-SYN-002
python3 -m vericlaim CLM-SYN-003
python3 -m vericlaim CLM-SYN-004
python3 -m vericlaim.web
```

## Points à expliquer au jury

- Ollama n'est pas obligatoire et n'est pas utilisé pour les décisions critiques.
- VehiDE et la vision réelle sont optionnels ; aucun checkpoint n'est commité.
- Le score de fraude est un signal explicable, pas une preuve.
- L'e-mail reste `not_configured` sans SMTP.

## Fichiers à lire

- `RESULTS_REPORT.md` : résultats, métriques et limites ;
- `PRESENTATION.md` : script de démonstration ;
- `vericlaim/pipeline.py` : orchestration et décision ;
- `vericlaim/rag.py` : recherche des clauses ;
- `tests/test_pipeline.py` : tests de référence et régression `bris_de_glace`.
