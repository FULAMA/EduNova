# C1.2-A-R3 — Registre des preuves existantes et manquantes

## Code et documents consultés en lecture seule

| Source / symbole | Démontre réellement | Ne démontre pas | Confiance |
|---|---|---|---|
| `frontend/src/features/attendance/offline-attendance-queue.ts` : `openDatabase`, `getKey`, `enqueueOfflineAttendance`, `listOfflineAttendance`, `clearAllOfflineAttendance` | IndexedDB v1 stores `keys/batches/cache`; index/clé utilisateur seul; clé AES-GCM non extractible stockée dans IDB; payload chiffré; liste déchiffre; clear global efface les trois stores. | Frontière tenant/appareil, clé enveloppée/PRF, idempotence serveur, intégrité de résultat ou récupération sûre après changement de compte. | Élevée pour code lu; comportement navigateur non exécuté. |
| `frontend/src/features/auth/services/auth.service.ts` : `logout()` | Appelle tentative revoke puis `clearAllOfflineAttendance` (confirmé aussi par diagnostic C1). | Reprise, confirmation préalable ou conservation sélective. | Élevée pour appel; aucun scénario exécuté. |
| `frontend/src/features/attendance/attendance.service.ts` : bulk | Appelle `/attendance/bulk` via API client. | Header Idempotency-Key, receipt, reconcile, endpoint permis. | Élevée pour code route client. |
| `src/presentation/api/routes/attendance.py` : `record_class_attendance` | Route `POST /attendance/bulk`, tenant/session/role fournis au use case; erreurs intégrité→409, permission→403, valeur→400. | Codes métier différenciés, résultat idempotent, receipt, revue/outbox atomiques. | Élevée pour handler. |
| `src/academic/application/use_cases/record_class_attendance.py` : `RecordClassAttendance.execute` | Valide période/année, doublons dans requête, rôle enseignant affecté, affectation active classe/année; prépare puis `record_many`. | Intervalle historique `effectiveAt`, batch idempotent, transaction multi-agrégat revue/receipt/outbox. | Élevée pour use case lu; garantie repository à auditer/tester. |
| `AttendancePage.tsx` : `syncPendingAttendance` | Déclenche synchronisation depuis page/online; diagnostic C1 documente 409 et comparaison roster courant. | Résultat après crash sans navigateur, idempotence serveur. | Moyenne/élevée, lecture statique. |
| Tests attendance existants sous `frontend/src/features/attendance` | Composants/services ont des tests ciblés. | IndexedDB réel, multi-tenant, navigateur E2E, reprise après reboot, DB parité. | Élevée pour existence; pas exécutés R3. |
| Rapports R1/R2/R4/C1.1 et C1.2-A | Contrats proposés, arbitrages et risques consignés. | Décision signée, code actif ou résultat d'un test non exécuté. | Élevée sur contenu des fichiers présents. |

## Pièces non trouvées ou preuves insuffisantes

Pas d'API idempotence batch/permis/reconcile démontrée. Pas de signature/registre permit ou KMS/HSM établi. Pas de clé HMAC versionnée/alias/tombstone attendance démontrés. Pas d'affectation temporelle semi-ouverte prouvée dans ce workflow. Pas d'unité de transaction démontrée réunissant attendance/history/review/receipt/audit/outbox. Pas de matrice de permissions C1.2 signée. Aucun avis juridique RDC sourcé et aucun formulaire établissement rempli/signé. Aucun test R3 exécuté; les suites existantes ne constituent pas la preuve de ces invariants.

## Prochaines preuves requises

Papiers signés pour B-01/02/05/06/07/08/09/15/16; revue crypto et inventaire réel B-03/04; tests authenticator/appareils B-12/13; tests jetables transaction/concurrence SQLite+PostgreSQL B-14; essais retry/reconcile B-10/11. Voir matrice tests de conception R1 et plan R2; toutes ces exécutions sont futures.

## Matrice de traçabilité des tests (planifiés, zéro exécuté ici)

| Domaine / identifiants de conception | Preuve attendue | Nature à reporter distinctement |
|---|---|---|
| API-T01..T16, idempotence/reconcile | Collision non mutante, replay, 202/425, résultat inconnu, scopes | Contrat/API HTTP + test intégration |
| PERM-T01..T16 | Allow/deny par profil, scope tenant, expiration/révocation, quota | Unitaire puis intégration/API |
| ATT-T01..T08 | Frontières reserve/dispatch/résultat, crash, timeout, retry budgets | Unitaire/intégration; pas navigateur |
| REVIEW-T03/T04/T05/T06/T09/T10 | Séparation, rejet/no-op, notification, preuve | Intégration métier et DB |
| COR-T07/T08/T10 | Délégation révoquée, correction versionnée, séparation/mono-personne | Intégration métier et DB |
| HIST-T01..T07 | Bornes, fuseau, transferts, trou/overlap, import, tenant | Intégration métier; cas signés établissement |
| DB-T01/T02 | Rollback, concurrence, receipt/history/outbox dans les deux moteurs | Intégration sur bases jetables exclusivement |
| BROWSER-T05 + cas offline C1 | Changement de compte/tenant, fermeture, reprise, verrouillage | Véritable navigateur E2E sur profil isolé; composant ne suffit pas |

Chaque rapport futur doit inclure la commande, version/build, données isolées, sortie, résultat, artefact et limites. Les noms de tests ci-dessus sont des références de conception des livrables R1/R2, pas la preuve qu'ils existent tous dans le dépôt ni qu'ils ont été lancés.
