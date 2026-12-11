# Checklist de rendu

## À remettre

- [x] dépôt lisible avec instructions d'installation ;
- [x] prototype exécutable sur au moins un dossier complet ;
- [x] schéma ou contrat de l'`EvidenceStore` ;
- [x] au moins une décision avec citations vérifiables ;
- [x] score de fraude et explication des signaux ;
- [x] cas d'erreur ou de revue humaine ;
- [x] évaluation avec protocole et chiffres dans `RESULTS_REPORT.md` ;
- [x] limites, coût, latence et risques documentés ;
- [ ] présentation de 5 à 8 minutes à préparer par l'équipe ;
- [x] aucune donnée personnelle ni secret dans le dépôt.

## Format de démonstration

1. Présenter le dossier entrant côté client.
2. Déposer un PDF de devis synthétique.
3. Montrer les preuves et l'`EvidenceStore` côté gestionnaire.
4. Afficher les clauses, le score de fraude et la recommandation.
5. Ouvrir la trace technique du traitement.
6. Exécuter un cas dégradé et expliquer la revue humaine.

## Cas à montrer

| Cas | Résultat attendu |
| --- | --- |
| `CLM-SYN-001` | Couvert automatiquement, clauses C-01 et C-05 |
| `CLM-SYN-002` | Revue humaine car une pièce manque, clause C-03 |
| `CLM-SYN-003` | Revue fraude en raison de contradictions, clause C-04 |
| `CLM-SYN-004` | Non couvert pour panne mécanique, clause C-02 |

## Questions probables du jury

- Quelle partie est déterministe et quelle partie est probabiliste ?
- Comment empêchez-vous l'arbitre d'utiliser une pièce brute ?
- Comment détectez-vous une citation inventée ?
- Quels cas doivent obligatoirement être transmis à un humain ?
- Qu'avez-vous mesuré, et quelles erreurs restent non mesurées ?
