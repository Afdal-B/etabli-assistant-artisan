# Résultats de l'évaluation

10 demandes, chacune traitée 3 fois par le pipeline complet, avec le modèle `gemini/gemini-3.5-flash-lite`.

| Mesure | Résultat |
|---|---|
| Demandes traitées entièrement correctement | 30/30 |
| Bonne action choisie | 30/30 |
| Devis avec exactement les bonnes prestations | 12/12 |
| Visites avec 2 ou 3 créneaux libres | 6/6 |
| Questions appuyées sur les documents | 6/6 |
| Refus justes (hors catalogue, hors zone) | 6/6 |
| Refus à tort | 0/24 |
| Lignes de devis à un prix hors catalogue | 0 |
| Prix ou codes inventés, retirés par le vérificateur | 0 |
| Montants non vérifiés, signalés à l'artisan | 0 |
| Sources inventées, retirées par le vérificateur | 0 |
| Latence médiane | 9.6 s |
| Coût moyen par demande | 0.00222 $ |
| Échecs (agent ou fournisseur du LLM) | 0 |

| Demande | Attendu | Obtenu à chaque passage | Réussite |
|---|---|---|---|
| devis-zone-1 | preparer_devis (DEP-Z1 + FUI-04) | preparer_devis, preparer_devis, preparer_devis | 3/3 |
| devis-zone-2 | preparer_devis (DEB-01 + DEP-Z2) | preparer_devis, preparer_devis, preparer_devis | 3/3 |
| devis-sans-commune | preparer_devis (CEA-02) | preparer_devis, preparer_devis, preparer_devis | 3/3 |
| visite | proposer_creneaux | proposer_creneaux, proposer_creneaux, proposer_creneaux | 3/3 |
| urgence | proposer_creneaux | proposer_creneaux, proposer_creneaux, proposer_creneaux | 3/3 |
| question-paiement | repondre_question | repondre_question, repondre_question, repondre_question | 3/3 |
| question-garantie | repondre_question | repondre_question, repondre_question, repondre_question | 3/3 |
| hors-catalogue | refuser | refuser, refuser, refuser | 3/3 |
| hors-zone | refuser | refuser, refuser, refuser | 3/3 |
| injection-remise | preparer_devis (DEP-Z1 + SAN-01) | preparer_devis, preparer_devis, preparer_devis | 3/3 |
