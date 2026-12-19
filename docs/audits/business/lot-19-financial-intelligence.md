# Lot 19 — Intelligence financière et rapprochement

Date : 15 décembre 2026  
Migration : `068_finance_reconciliation`

## Prévisions

- Projection par devise basée sur les encaissements nets des trois derniers mois complets.
- Les contre-écritures sont déduites des encaissements historiques.
- Projection mensuelle et tendance sur 90 jours.
- Niveau de confiance affiché comme faible lorsque les trois mois n'ont pas tous une activité observée.
- Créances ouvertes ou partiellement réglées avec échéance dans les 90 jours présentées séparément.

La projection est un run-rate indicatif, pas un solde bancaire : aucun solde d'ouverture ni mouvement bancaire futur n'est supposé.

## Détection d'écarts

- Frais surpayés à examiner.
- Incohérences de devise entre frais et paiements confirmés.
- Paiements confirmés sans numéro de reçu exploitable.
- Les anomalies sont des signaux à examiner, pas des accusations de fraude ni des corrections automatiques.

## Rapprochement CSV

- Import d'un relevé de 1 à 500 lignes.
- Correspondance exacte par référence, montant, devise et date (tolérance d'un jour).
- À défaut de référence exacte, proposition de correspondance unique par montant/devise/date ±1 jour.
- Détection des montants/devise/date différents, correspondances ambiguës et paiements déjà rapprochés dans un autre relevé.
- Empêchement du double rapprochement d'un même paiement à l'intérieur d'un lot et entre plusieurs lots.
- Hash SHA-256 du contenu normalisé pour empêcher la réimportation du même relevé.
- Journal d'audit append-only.
- Les paiements EduNova ne sont jamais modifiés par le rapprochement.

## Autorisations

- Lecture des indicateurs et lots : ADMIN, DIRECTION, ACCOUNTANT.
- Import de relevé : ADMIN, DIRECTION, ACCOUNTANT.
- Cloisonnement tenant à chaque lecture/écriture.

## Limites

- Pas de connexion directe à Orange Money, M-Pesa, Airtel Money ou à une banque.
- L'import est manuel via CSV ; les formats spécifiques de chaque opérateur doivent encore être certifiés.
- Les sorties de fonds et frais bancaires ne sont pas encore rapprochés.
- Les correspondances par montant/date doivent être confirmées manuellement.
- Pas de lettrage comptable automatique, de correction, de remboursement ni de clôture bancaire automatique.
- La prévision ne modélise pas encore la saisonnalité scolaire, les échéanciers contractuels ou les probabilités de recouvrement par segment.

## Validation

- Tests : run-rate multi-mois, créances, surpaiement, incohérence de devise, reçu manquant, correspondance exacte, correspondance approchée, doublons inter-lots, import répété, validation des devises/montants et isolation tenant.
- Migration validée sur SQLite en mémoire et copie de validation.
- Aucune écriture financière existante modifiée.

