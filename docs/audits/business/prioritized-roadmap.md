# Feuille de route priorisée

Dépôt : `E:\EduNova-projet`. Ce document recommande un ordre de traitement des lacunes G1-G20 (voir `gaps-and-risks.md`). Aucune implémentation n'est incluse ici : chaque lot nécessitera une autorisation et un périmètre explicitement définis.

## Principe d'ordonnancement

1. Débloquer d'abord les parcours rompus qui empêchent un établissement de fonctionner (P0).
2. Rendre visible et conforme ce qui existe déjà en backend (P1) — coût faible, valeur immédiate, peu de risque de régression.
3. Trancher les choix produit structurants avant d'engager les chantiers coûteux (P2) — plusieurs dépendent d'une décision du propriétaire.

## P0 — Parcours bloquants (production vitale)

| Lot | Lacune | Contenu recommandé | Dépendances |
|---|---|---|---|
| R0.1 | G1 | Use cases + routes + écran de création de classes et options (voir les use cases existants `academic_catalogues.py` comme modèle : entité, repository, use case, route, service frontend) | Avant tout le reste |
| R0.2 | G6 | Brancher l'écran d'inscriptions/transferts sur `POST/PUT /enrollments` ; ajouter un test HTTP du router ; décider du gating de période (constat : seule l'année CLOSE bloque) | R0.1 (classes obligatoires pour inscrire) |
| R0.3 | G3 | Ouvrir au PROF la saisie des résultats restreinte à ses affectations actives (`teacher_assignments` déjà persistées et vérifiées côté use case à créer) + écran de saisie dans `TeacherPortalPage` | - |
| R0.4 | G4 | Écran d'émission des bulletins (préparation/émission/consultation) branché sur les routes existantes ; élargir la consultation aux ADMIN/DIRECTION (décision d'arbitrage k) | Délibérations déjà opérationnelles |

Justification : sans R0.1 aucun établissement ne démarre ; R0.2 et R0.3 complètent les deux flux cœur (scolarité, enseignant) ; R0.4 rend accessible le document officiel déjà produit par le backend.

## P1 — Conformité et visibilité (coût faible, valeur rapide)

| Lot | Lacune | Contenu recommandé | Dépendances |
|---|---|---|---|
| R1.1 | G7 | Écran d'annonces (les routes existent) ; cloche de notifications in-app ; wiring réel de Brevo sur les relances d'arriérés | Arbitrage e (canaux) |
| R1.2 | G8 | Exports CSV : élèves, paiements, arriérés (aucune dépendance : les routes de liste existent) | - |
| R1.3 | G12 | Enrichissement des PDF : noms des matières et de l'élève dans les bulletins, reçu multi-lignes (fpdf2 déjà présent) | - |
| R1.4 | G10 | Table `ai_generations` (traçabilité), clé Gemini dans `Settings`, exposition de la source (LLM vs heuristique) dans la réponse | - |
| R1.5 | G14 | Tests du use case `GetDirectionDashboard` (taux de recouvrement avec contre-passations) | - |
| R1.6 | G15 | Compléments UI : édition et cycle de vie élèves, écran d'affectations enseignant, import CSV élèves, unlink parent/élève, consultations parent (presences/finances) | - |

## P2 — Choix structurants et chantiers lourds

| Lot | Lacune | Contenu recommandé | Pré-condition |
|---|---|---|---|
| R2.1 | G2 | Arbitrage : implémenter un vrai provider Mobile Money (Flutterwave réel + webhook signé, ou provider MoMo direct) ou retirer le module du périmètre produit. Toute démonstration actuelle est un mock. | Arbitrage d |
| R2.2 | G9 | Migration PostgreSQL + stratégie d'isolation (RLS ou schéma par tenant). À n'engager qu'avec une cible d'échelle définie. | Arbitrage i |
| R2.3 | G5 | Emplois du temps : entités créneaux, gestion des conflits de salle/enseignant, vue grille. Chantier conséquent, sans dépendance bloquante au-delà de R0.1. | Arbitrage g |
| R2.4 | G13 | Mobile : `SecureStorage` Flutter (remplacer `MemorySessionStore`), stratégie de cache hors ligne, extension du PWA sw.js si la promesse offline est contractuelle. | Arbitrage h |
| R2.5 | G16, G18, G19 | Hygiène : aligner les colonnes de statut doubles (`status` vs `lifecycle_status`), passer la préparation de délibération en POST, provisionnement du profil d'établissement, suppression de l'alias `src/tenancy/.../register_establishment.py` | - |
| R2.6 | G17, G20 | Décisions : chaînage dispute acceptée → correction de note ; créer le curriculum ou assumer l'absence. | Arbitrages c et f |

## Dépendances transverses

```
R0.1 ─→ R0.2 ─→ (promotion par délibérations)
R0.3 ─→ R0.4
R2.1 ←─ R1.1 (le canal de notification dessert aussi les reçus de paiement en ligne)
R2.2 ←─ G16 (aligner les statuts avant toute migration de schéma lourde)
```

## Risques de régression à surveiller lors de l'exécution

- R0.3 : ne pas casser la règle « ADMIN/DIRECTION only » sur les autres écritures académiques (le périmètre PROF doit être strictement limité aux affectations actives).
- R0.4 : conserver l'immutabilité comptable des bulletins (les correctifs passent par les routes de correction dédiées).
- R2.5 : les alignements de statuts touchent les données historiques — migrations à valider sur des bases temporaires isolées uniquement.
- R1.x : aucun changement de contrat HTTP existant ; uniquement des ajouts.

## hors périmètre de ce document

Estimation d'effort chiffrée, jalons calendaire, répartition d'équipe : non dérivables de l'audit en lecture seule. À produire une fois les arbitrages P2 tranchés.
