# Graphe des Dépendances et Interopérabilité — EduNova (`FULAMA/EduNova`)

## 1. Graphe des Dépendances entre Pull Requests et Migrations

```mermaid
flowchart TD
    OM["origin/main (d0fc098, migrations 001..046)"]
    PB["Phase B: Stabilisation MyPy/Bandit/Tests + migration 047 (0d0138e)"]
    F1["Step F1: Hardening Secu + PR #1 headers + security-hardening-2026-11-21 (a601a4d)"]
    PR16["PR #16: Academic Calendars (mig. 039 -> 048)"]
    PR18["PR #18: School Profiles + Audit (mig. 040, 041 -> 049, 050)"]
    PR19["PR #19: School Profile Email Validation"]
    F2["Step F2: Pile #16 + #18 + #19 consolidée (aa1cd1a)"]
    PR3["PR #3: Soldes multidevises + 97aad1f/726fc95"]
    F3["Step F3: Soldes & Decimal exacts (574d560)"]
    PR22["PR #22: Cycles de vie métier (mig. 047 -> 051)"]
    F4["Step F4: Lifecycles + get_active_membership_role + Fix INSERT/UPDATE 048 (f0111d9)"]
    PR20["PR #20: Audit préalable Rust/C (c79059b)"]
    PR21["PR #21: PoC Rust/C ABI (ISOLÉE - non fusionnée)"]
    FE["Fix Frontend origin/main: PageHeader, portals.css, StudentAccountPanel (3ea0435)"]

    OM --> PB
    PB --> F1
    F1 --> F2
    PR16 --> PR18 --> PR19 --> F2
    F2 --> F3
    PR3 --> F3
    F3 --> F4
    PR22 --> F4
    F4 --> PR20 --> FE
    OM -.->|"Expérimentation séparée"| PR21
```

---

## 2. Chaîne de Dépendances Strictes Respectée

1. **Socle sain avant intégration (`0d0138e` & `a601a4d`)** : Résolution des erreurs MyPy/Bandit/FK de `origin/main` et fermeture des failles 2FA/CORS/IDOR avant toute nouvelle fonctionnalité.
2. **Pile empilée `#16 -> #18 -> #19` (`aa1cd1a`)** :
   - PR #18 (`feat/school-profile-domain`) était basée sur PR #16 (`feat/academic-calendar-domain`).
   - PR #19 (`fix/school-profile-email-validation`) corrigeait PR #18.
   - Intégrées ensemble en renumérotant leurs migrations (`039..041 -> 048..050`).
3. **Soldes multidevises PR #3 + Exact Decimal (`574d560`)** :
   - Intégration des soldes par devise sur `BillingSummaryResponse.balances` avant PR #22, en anticipant `ReceiptStatus.AMENDED` (`receipt_status in {"REVERSED", "AMENDED"}`).
4. **Cycles de vie PR #22 (`f0111d9`)** :
   - Dépend de l'existence finale d'`AcademicPeriod` (#16) pour fusionner `academic_calendar_id` + `status` sans écraser l'un ou l'autre, et occupe la version de migration **`051`** (après `047` enrollments et `048..050` calendars/profiles).

---

## 3. Architecture Intermodules et Prévention du Couplage

- **Contrats explicites** :
  - Chaque domaine expose ses propres interfaces (`*Repository`, `*Gateway`) dans `<context>/application/interfaces/`.
  - `src/presentation/api/container.py` assemble les implémentations SQLite/HTTP concrètes vers les use cases sans que le domaine n'importe `sqlite3` ou `fastapi`.
- **Événements d'audit transversaux (`src/shared/domain/lifecycle.py`)** :
  - Contrat partagé léger `LifecycleAuditEvent` + `create_lifecycle_event(...)`, persisté atomiquement dans la même connexion/transaction SQLite via `SQLiteLifecycleAuditRepository.save_event(..., connection)` au lieu d'introduire un bus asynchrone risquant des incohérences transactionnelles.
- **Dépendances circulaires** : Aucune dépendance circulaire détectée (vérifié par compilation complète et `mypy --explicit-package-bases src tools/edunova` sur 529 fichiers sans erreur).
