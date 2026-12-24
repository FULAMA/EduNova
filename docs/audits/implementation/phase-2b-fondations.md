# EduNova — Phase 2B : fondations du cycle

**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD initial :** `23baf6e`  
**Périmètre traité :** cohérence de l’affectation active avec l’inscription et expérience d’activation.

## Travail réalisé

Le chemin d’activation d’une affectation vérifie maintenant, dans la transaction SQLite qui effectue la mise à jour, qu’une inscription active existe pour le même tenant, le même élève, la même année et la même classe. Une inscription absente ou incohérente provoque un conflit explicite; l’affectation reste en brouillon. Le contrôle est dans le repository transactionnel, donc il couvre le parcours HTTP et l’écriture conditionnelle réelle, pas seulement l’interface.

La page « Années et inscriptions » explique désormais que l’admission initiale crée l’inscription et l’affectation ensemble, et qu’une affectation séparée ne peut devenir active qu’avec une inscription correspondante.

Fichiers modifiés pour cette phase :

- `src/infrastructure/repositories/sqlite_student_assignment_repository.py`
- `src/presentation/api/routes/student_assignments.py`
- `frontend/src/features/enrollments/EnrollmentsPage.tsx`
- `tests/integration/test_school_years_assignments_http.py`
- `tests/isolated/test_academic_persistence_concurrency.py`

Aucune migration n’était nécessaire. Les parcours atomiques d’inscription, transfert et promotion sont restés en place.

## Scénarios et validation

- Activation sans inscription correspondante : conflit HTTP 409; l’affectation reste `DRAFT`.
- Inscription active dans une autre classe : conflit HTTP 409; pas d’affectation active incohérente.
- Activation avec inscription concordante : acceptée.
- Deux activations concurrentes : l’unicité de l’affectation active reste garantie.
- Promotion annuelle atomique/idempotente et rollback d’inscription cible : régression couverte.

Tests isolés exécutés :

- Backend : `test_school_years_assignments_http.py`, `test_academic_persistence_concurrency.py`, `test_sqlite_enrollment_repository.py`, `test_annual_reviews_http.py`, `test_school_years_and_assignments_use_cases.py` — **49 réussis**.
- Frontend : `EnrollmentsPage.test.tsx` — **23 réussis**.
- Deux avertissements de dépréciation FastAPI/Starlette et OpenTelemetry; aucun échec.

## Risques et suite

Cette correction supprime un chemin de divergence précis, mais ne prouve pas que chaque inscription active doit toujours avoir une affectation active. Un élève temporairement non affecté peut représenter un état administratif voulu; aucune contrainte inverse n’a été ajoutée.

Les changements après clôture, l’admission préalable, la capacité des classes et le redoublement restent suspendus aux décisions métier listées dans `phase-2a-audit-cycle-scolaire.md`. Ils n’ont pas été transformés en règles implicites.

**PHASE 2B — TERMINÉE POUR L’INVARIANT TRAITÉ; autres décisions documentées**

**MIGRATION : AUCUNE**  
**BASES UTILISATEUR : INTACTES**  
**COMMIT / PUSH : AUCUN**
