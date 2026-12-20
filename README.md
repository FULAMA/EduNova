# EduNova

Plateforme SaaS multi-tenants de gestion scolaire (Python 3.13 / FastAPI / PostgreSQL 17 ou 18 + SQLite en développement local + React / TypeScript / Vite / Panda CSS), structurée selon les principes **Clean Architecture** et **Domain-Driven Design (DDD)**.

---

## Architecture du Projet

### Backend (`src/`)
- `src/identity/` : Authentification JWT, refresh tokens avec rotation (`jti`), MFA/TOTP anti-rejeu, Google OAuth nonces, liens compte élève / parent.
- `src/tenancy/` : Établissements (`Tenant`), adhésions/rôles par établissement (`Membership`), unité de travail de provisioning.
- `src/academic/` : Élèves (`Student`), inscriptions (`Enrollment`), années, calendriers, périodes, classes, matières, affectations, relevés de notes, délibérations, bulletins PDF, contestations de notes, analyse de risque et assistant IA pédagogique.
- `src/school/` : Fiche établissement multi-tenant (`SchoolProfile`) avec piste d'audit immuable.
- `src/billing/` : Frais (`Charge`), catalogue de frais (`FeeType` avec snapshots versionnés), paiements idempotents, contre-écritures comptables, reçus PDF, soldes multidevises (`USD` / `CDF`).
- `src/integrations/` : Adaptateurs et contrats pour notifications, LMS, visioconférence et passerelles externes.
- `src/shared/` : Contexte tenant (`TenantContext`), contrat d'audit des cycles de vie (`LifecycleAuditEvent`).
- `src/infrastructure/` : Moteurs SQLite local et PostgreSQL 18, 90 migrations ordonnées (`001` à `090`), dépôts, sécurité JWT, rendu PDF (`fpdf2`).
- `src/presentation/` : API FastAPI (`create_app`), conteneur DI (`ApplicationContainer`), contrôle d'accès RBAC strict par adhésion (`get_active_membership_role`, `require_role`), schémas Pydantic.

### Frontend (`frontend/`)
- React + TypeScript + Vite + Panda CSS + Vitest (`frontend/src/features/*`, `frontend/src/shared/*`).

### Documentation et Audits (`docs/`)
- Rapports d'audit et de consolidation : `docs/audit/` (architecture, sécurité, base de données, registre PR `#1`–`#22`, graphe de dépendances, feuille de route, rapport d'intégration).
- Règles métier & cycles de vie : `docs/decisions/EDUNOVA_50_DECISIONS_METIER_CYCLES_DE_VIE_v1.md`.
- Note d'architecture Rust/C : `docs/architecture/AUDIT_PREALABLE_RUST_C.md`.

---

## Démarrage et Vérifications Locales

Pour un démarrage Windows sécurisé et reproductible, utiliser `start.ps1`. Les scripts utilisent le worktree courant, écoutent sur loopback par défaut et désactivent le seed de démonstration. Voir `docs/engineering/LOCAL_DEVELOPMENT.md` pour les paramètres et l'activation explicite d'un seed local jetable.

### PostgreSQL local

PostgreSQL est utilisé en staging et en production. Le mode local conserve SQLite par défaut pour ne pas changer les habitudes de développement. Pour préparer un nouveau cluster PostgreSQL 18 (ou 17 si 18 n'est pas installé) isolé dans `.local-data` et lancer EduNova dessus :

```powershell
.\start_postgresql.ps1
```

Le script utilise PostgreSQL 18 (ou 17) installé sur Windows, écoute uniquement sur `127.0.0.1:55432`, génère un mot de passe conservé localement dans un fichier ignoré par Git, crée une base vide `edunova`, puis démarre EduNova. Les anciennes données SQLite ne sont pas copiées. Pour créer la base sans lancer l'application, ajouter `-PrepareOnly`. Pour éviter un conflit de port, définir `EDUNOVA_POSTGRES_PORT` avant de lancer le script.

La connexion de l'application est contrôlée par `EDUNOVA_DATABASE_URL`, par exemple `postgresql://edunova:mot-de-passe@127.0.0.1:55432/edunova`. Les URL PostgreSQL sont obligatoires en `staging` et `production`; en développement, leur absence conserve SQLite.

Au premier démarrage, EduNova traduit le schéma de ses 90 migrations SQLite vers PostgreSQL, y compris les index tenant et les règles d'intégrité portées par les déclencheurs. Une évolution future du schéma devra inclure et valider son adaptation PostgreSQL avant le déploiement.

### Backend (Python 3.13)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# Compilation, typage, lint, sécurité et tests
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\mypy.exe --explicit-package-bases src tools/edunova
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\bandit.exe -r src -ll
.\.venv\Scripts\pytest.exe -q --basetemp=.pytest_tmp
```

### Frontend (Node 22)
```powershell
Set-Location frontend
npm ci
npx tsc --noEmit
npm test
npm run build
```

---

## Base de Données et Sécurité
- En développement local, les migrations SQLite (`src/infrastructure/persistence/migrations/versions/`) s'exécutent dans des `SAVEPOINT` atomiques via `SQLiteDatabase.initialize()`.
- PostgreSQL utilise le même schéma logique, un pool de connexions, des transactions et des déclencheurs SQL natifs pour conserver les règles d'intégrité et d'isolation multi-tenant.
- Les bases locales (`edunova.db`, `edunova_dev.db`) sont ignorées par Git (`.gitignore`) ; les tests automatisés utilisent exclusivement des bases SQLite en mémoire (`:memory:`) ou des répertoires temporaires isolés.
- En environnement `staging` et `production`, la configuration refuse les secrets JWT faibles ou par défaut (`JWT_SECRET_KEY`), n'active pas la regex CORS loopback locale et injecte les en-têtes `Content-Security-Policy` et `Cache-Control: no-store` sur les réponses API.
