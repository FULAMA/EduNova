# Lot 18 — Copilote IA de direction

Date : 15 décembre 2026  
Route : `GET /direction/copilot/summary`  
Migration : aucune migration dédiée.

## Périmètre d'analyse

Le copilote consolide des indicateurs de direction issus des dépôts métier :

- effectifs et inscriptions ;
- répartition des comptes du personnel par rôle et dossiers RH ;
- demandes de congé et invitations en attente/expirées ;
- demandes de documents administratifs ;
- frais attendus, encaissements, soldes dus et taux de recouvrement par devise ;
- frais échus et écarts de surpaiement.

## Fonctionnement

- Le mode déterministe local constitue le comportement par défaut.
- Le mode IA optionnel utilise la passerelle multi-fournisseurs du Lot 14.
- Le fournisseur externe ne reçoit que des indicateurs agrégés, sans nom, e-mail, identifiant ou donnée scolaire individuelle.
- L'opt-in `EDUNOVA_AI_ALLOW_AGGREGATE_BUSINESS_DATA` est désactivé par défaut.
- Les recommandations sont liées à une clé de métrique réellement présente dans les données.
- Les recommandations ne contiennent pas de chiffres inventés et exigent une validation humaine.
- Le copilote ne modifie aucun dossier, paiement, statut d'inscription ou décision RH.

## Sécurité et limites

- Accès protégé par les permissions de tableau de bord de direction et d'analyse financière.
- Les alertes sont des signaux de contrôle, pas des preuves de fraude.
- Les agrégats dépendent de la qualité et de la fraîcheur des données sources.
- Pas encore d'historique des décisions de direction ni de suivi des recommandations acceptées/refusées.
- Pas de prévision financière avancée dans ce copilote : la projection de trésorerie et le rapprochement sont traités par le Lot 19.

## Validation

- Tests de synthèse déterministe, agrégation, alertes, consentement IA et filtrage des recommandations.
- Aucun fournisseur externe appelé pendant les tests.
- L'environnement de validation est démarré avec l'opt-in agrégé désactivé.

