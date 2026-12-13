# Feuille de Route de Stabilisation et Consolidation — EduNova

## 1. Travaux Réalisés par Phases (`stabilization/audit-and-consolidation`)

| Phase | Contenu | Commit | État |
|---|---|---|---|
| **Phase A** | Audit Git/PR/DB, sauvegarde de l'état local (`main` @ `7de2882` intact, WIP @ `cd6eaaa` sur `wip/local-snapshot-2026-12-04`) | Branches créées | **TERMINÉ** |
| **Phase B** | Résolution des 3 erreurs MyPy CI, 5 alertes Bandit Medium sans `#nosec`, migration `047` FK `enrollments`, alignement tests étudiants | `0d0138e` | **TERMINÉ** |
| **Phase C / F1** | Durcissement 2FA (`security/edunova-hardening-2026-11-21`), RBAC/IDOR `grade_disputes`, CORS prod/dev, CSP/Cache-Control, fix `Enrollment.transfer()`, nettoyage fichiers frontend dupliqués sous `src/features/` | `a601a4d` | **TERMINÉ** |
| **Phase D & F2** | Audit PR #16+#18+#19, renumérotation migrations `048..050`, regex email domaine alignée, fusion CI Node 22 + Vitest + Build, fusion 3-way `container.py`/`app.py` | `aa1cd1a` | **TERMINÉ** |
| **Phase F3** | Intégration PR #3 (soldes multidevises) + exact Decimal `97aad1f` + isolation multi-tenant `726fc95` | `574d560` | **TERMINÉ** |
| **Phase F4** | Audit complet des 15 cycles de vie + intégration PR #22 (migration `051`, fusion `AcademicPeriod`, `get_active_membership_role`, cohérence `__post_init__` / dépôts SQLite, SQL statique sans `B608`, fix `INSERT`/`UPDATE` trigger `048`) | `f0111d9` | **TERMINÉ** |
| **Phase F5** | Intégration documentation audit Rust/C (PR #20) ; conservation séparée du PoC Rust/C (PR #21) | `c79059b` | **TERMINÉ** |
| **Phase F6** | Rétablissement des 3 composants frontend manquants référencés par `origin/main` (`PageHeader`, `portals.css`, `StudentAccountPanel`) | `3ea0435` | **TERMINÉ** |
| **Phase G** | Production des 7 rapports d'audit (`docs/audit/`) et mise à jour de `README.md` | En cours de validation | **FINALISÉ** |

---

## 2. Plan d'Actions Post-Consolidation (Hors Fusion Automatique)

1. **Revue humaine & PR de consolidation vers `main`** :
   - Ouvrir une Pull Request de `stabilization/audit-and-consolidation` vers `origin/main` après revue des commits `0d0138e..HEAD`.
   - Clôturer les PRs obsolètes (`#1`, `#2`, `#5`, `#6`, `#8`, `#9`, `#17`) et les PRs intégrées (`#3`, `#16`, `#18`, `#19`, `#20`, `#22`) avec référence au commit de consolidation.
   - Conserver `#21` (`feat/academic-average-native-poc`) dans une branche isolée tant qu'un benchmark réel ne justifie pas le coût de build natif FFI.
2. **Durcissement des dépendances Python (`pip-audit`)** :
   - Mettre à niveau l'environnement virtuel selon `pyproject.toml` (`PyJWT==2.15.0`, `pytest==9.0.3`) et fixer `certifi>=2026.10.18`, `filelock>=4.3.0`, `pyasn1>=0.6.5`, `setuptools>=84.1.0`, `gitpython>=3.2.1`.
   - Supprimer `continue-on-error: true` sur l'étape `pip-audit` dans `.github/workflows/edunova-ci.yml`.
3. **Suite des fonctionnalités 8–10 (`wip/local-snapshot-2026-12-04`)** :
   - Traiter le chantier des comptes élèves (`StudentAccountPanel` backend), abonnements plateforme et certificats dans une PR dédiée après correction des accès SQLite incompatibles (`self._db.fetch_one`/`row.get` -> `SQLiteDatabase.connect()`).
4. **Persistance V2 des Intégrations** :
   - Implémenter la persistance SQLite et le chiffrement des secrets de configuration pour `IntegrationProvider` et `Notification`, et remplacer le stub `flutterwave_payment_gateway.py` avant toute réactivation des passerelles de paiement.

---

## 3. État au 2025-12-09 (branche `feat/stabilization-phase-b`)

| Phase | État |
|---|---|
| A — Audit et inventaire | Terminée (rapport de diagnostic présenté) |
| B — Stabilisation technique | **Terminée** — commit `b8c907a` : MyPy 0 erreur, Ruff 0 erreur, Bandit 0 alerte, pip-audit OK, 1569 tests passés |
| C — Audit sécurité et migrations | **Terminée** — 55 migrations contrôlées sur base temporaire (intégité OK, idempotence OK) ; 1192 tests sécurité/unitaires verts ; risques résiduels documentés (rate limiter en mémoire) |
| D — Audit des PR | **Terminée** — registre mis à jour (§3 du registre PR) : 19 PR ouvertes supersédées/vérifiées absorbées, #21 à conserver séparément, #22 chevauchement majeur à arbitrer |
| E — Correction des PR acceptables | Sans objet — aucune PR ouverte restante à corriger (toutes absorbées ou rejetées avec justification) |
| F — Intégration progressive | En attente — branche de consolidation + PR vers `origin/main` à ouvrir après validation humaine (148+ commits locaux non poussés) |
| G — Validation complète | Contrôles locaux verts ; CI GitHub à déclencher via push de branche (jamais `main`) |
| H — PR finales vers `main` | Préparées dès validation humaine — fusion interdite sans autorisation explicite |
