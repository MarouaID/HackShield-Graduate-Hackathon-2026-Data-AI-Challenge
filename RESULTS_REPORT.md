# Rapport de résultats VeriClaim / NeuraX

## 1. Périmètre livré

Cette version implémente le niveau intermédiaire recommandé du hackathon :

- deux modalités actives : formulaire structuré et document PDF texte-sélectionnable ;
- validation du dossier et de la police ;
- extraction vers un `EvidenceStore` validé par JSON Schema ;
- retrieval contractuel déterministe par mots-clés et alias ;
- génération d'une explication RAG optionnelle avec Ollama ;
- validation des citations du RAG ;
- score de fraude élémentaire et explicable ;
- décision automatique ou orientation vers une revue humaine ;
- portail client et espace gestionnaire ;
- trace technique du traitement.

Le modèle Ollama ne décide jamais seul. Le coordinateur, les règles métier,
la validation des citations et la décision finale restent contrôlés par Python.

## 2. Architecture exécutée

```text
Formulaire + PDF
        ↓
Validation et extraction
        ↓
EvidenceStore
        ↓
Retrieval des clauses du contrat
        ↓
Ollama : explication JSON avec citations (optionnel)
        ↓
Validation JSON et citations
        ↓
Règles métier Python
        ↓
Décision automatique ou revue humaine
```

Le retrieval actuel est lexical et déterministe. Il est adapté au contrat
synthétique court du prototype. Aucun embedding ni base vectorielle n'est
nécessaire pour satisfaire le niveau intermédiaire choisi.

## 3. Exécution reproductible

Depuis la racine du dépôt :

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Mode déterministe, sans Ollama :

```bash
export VERICLAIM_OLLAMA_ENABLED=false
python -m vericlaim CLM-SYN-001
```

Mode avec explication RAG locale :

```bash
export VERICLAIM_OLLAMA_ENABLED=true
export VERICLAIM_OLLAMA_MODEL=qwen2.5:3b
python -m vericlaim CLM-SYN-001
```

Portail local :

```bash
python -m vericlaim.web
```

Le service Ollama doit être démarré localement pour le second mode. Si le
service est indisponible, le pipeline conserve une sortie observable et la
décision critique reste contrôlée par le moteur déterministe.

## 4. Résultats du jeu synthétique de référence

| Cas | Décision | Route | Score fraude | Clauses | Résultat |
| --- | --- | --- | ---: | --- | --- |
| `CLM-SYN-001` | `covered` | `automatic` | 0,12 | C-01, C-05 | Conforme |
| `CLM-SYN-002` | `undetermined` | `human_review` | 0,32 | C-03 | Conforme |
| `CLM-SYN-003` | `undetermined` | `fraud_review` | 0,82 | C-01, C-04 | Conforme |
| `CLM-SYN-004` | `not_covered` | `automatic` | 0,12 | C-02 | Conforme |

Résultat : **4/4 décisions conformes**.

Un score élevé signale un risque et déclenche une revue spécialisée. Il ne
constitue pas une preuve de fraude.

## 5. Tests automatisés

Résultat vérifié : **25/25 tests réussis**.

La suite couvre notamment :

- les quatre cas synthétiques ;
- l'extraction et la normalisation des preuves ;
- un vrai PDF texte-sélectionnable ;
- le rejet d'un upload non-PDF ;
- les fichiers manquants et documents vides ;
- les contradictions de date et de montant ;
- la négation dans la recherche de clauses ;
- le rejet d'une citation inexistante ;
- la validation des contrats JSON Schema ;
- la génération et le fallback Ollama ;
- le parcours du portail et de la revue humaine.

Une sortie qui cite un identifiant absent de l'`EvidenceStore` est rejetée
avec une erreur observable de type `citation_invalid`.

## 6. Test manuel client → gestionnaire

Le parcours a été vérifié avec un PDF réel synthétique :

- dépôt côté client ;
- extraction de la date du devis, du montant et de la zone ;
- traitement Ollama avec `qwen2.5:3b` ;
- affichage du RAG côté gestionnaire ;
- affichage des clauses et des preuves ;
- ouverture de la trace technique.

Résultat observé :

```text
PDF extraction       : ok
RAG                  : ok
Modèle               : qwen2.5:3b
Citations RAG        : valides
Clauses récupérées   : C-01, C-05
Moteur de décision   : déterministe
Validation humaine   : obligatoire avant résultat final
```

## 7. Comprendre les pourcentages affichés

Les pourcentages affichés à droite des preuves sont des **scores de confiance
d'extraction**, et non des probabilités statistiques de vérité.

| Élément | Valeur actuelle | Origine | Interprétation |
| --- | ---: | --- | --- |
| Date du formulaire | 100 % | Champ structuré validé | La date a été lue dans le formulaire et validée par le schéma |
| Description du formulaire | 100 % | Champ structuré validé | Le texte vient directement du formulaire |
| Montant du formulaire | 100 % | Nombre structuré validé | Le montant est numérique, fini et positif |
| Type du formulaire | 100 % | Champ structuré validé | Le type vient du formulaire normalisé |
| Police et garanties | 100 % | Données de police chargées | La police correspondante a été trouvée et validée |
| Montant du PDF | 99 % | Expression régulière + montant parsable | Le libellé et la valeur ont été reconnus dans le PDF |
| Date du PDF | 99 % | Expression régulière + date ISO valide | Le libellé et la date ont été reconnus dans le PDF |
| Zone du PDF | 95 % | Expression régulière sur texte libre | La valeur est lisible, mais sa formulation est moins standardisée |
| Clause contractuelle | 100 % | Clause connue du contrat | Le texte vient du contrat chargé, pas d'une prédiction |

Ainsi, **95 %, 99 % et 100 % ne sont pas des valeurs tirées au hasard**, mais
elles ne sont pas non plus calibrées par un jeu statistique. Ce sont des
valeurs heuristiques définies dans le code selon le niveau de fiabilité de la
source et de l'extraction.

Par exemple, le code attribue actuellement :

```text
formulaire structuré       → 1.00
montant/date PDF reconnus  → 0.99
zone PDF reconnue           → 0.95
clause du contrat          → 1.00
```

## 8. Différence entre les différents scores

### Confiance d'une preuve

Elle répond à la question :

> Avec quel niveau de confiance l'extracteur a-t-il obtenu ce champ ?

Elle ne prouve pas que le client dit vrai. Un formulaire peut contenir une
fausse information tout en étant correctement lu à 100 %.

### Confiance de décision

Elle est actuellement définie par les règles métier. Par exemple, une
collision couverte avec période de police, montant et franchise disponibles
reçoit une confiance de 0,91. Ce n'est pas une probabilité apprise par un
modèle.

### Score de fraude

Le score commence à 0,12 et ajoute des poids explicables :

```text
date incohérente       + 0,40
montant incohérent     + 0,30
document manquant      + 0,20
autre anomalie         + 0,10
```

Il s'agit d'un indicateur de risque, pas d'un modèle de fraude entraîné.

### Confiance RAG

La confiance RAG est une valeur produite par Ollama dans le JSON contraint.
Elle est contrôlée pour rester entre 0 et 1 et ses citations sont vérifiées,
mais elle n'est pas encore calibrée statistiquement.

## 9. Limites connues

- Les PDF scannés sans couche texte nécessitent de l'OCR, qui n'est pas inclus.
- Le retrieval contractuel est lexical, pas vectoriel.
- Les scores de confiance sont heuristiques et doivent être calibrés sur un
  jeu de documents annotés avant un usage réel.
- Le score de fraude n'est pas une précision de fraude et ne remplace pas un
  enquêteur.
- Les données de démonstration sont synthétiques et stockées localement.
- Le temps Ollama est beaucoup plus élevé que le mode déterministe ; les deux
  modes doivent être mesurés séparément.
- L'envoi SMTP peut être configuré localement, mais les envois réels doivent
  être testés avec les identifiants de l'équipe. La persistance cloud et
  l'authentification de production restent hors périmètre.

## 10. Conclusion

La version actuelle fournit une chaîne intermédiaire complète et traçable.
Les pourcentages affichés expliquent la fiabilité technique de l'extraction,
pas la vérité du dossier. Pour les transformer en probabilités validées, il
faudrait constituer un jeu annoté indépendant, mesurer l'exact-match ou la
précision/rappel par champ, puis calibrer les scores. Cette étape n'est pas
nécessaire pour le prototype du hackathon, mais elle serait indispensable en
production.
