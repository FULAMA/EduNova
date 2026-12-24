# EduNova — Phase 2C : finance scolaire

**Branche :** `codex/adr-002-003-004-implementation`  
**Périmètre traité :** frais, affectation par classe, encaissement espèces, paiements partiels, reçu, correction, consultation parent et limites des connecteurs.

## Résultat

Le parcours d’encaissement espèces est conservé et mieux documenté par son reçu. Un reçu PDF comporte maintenant l’établissement (nom, identifiant du tenant et logo configuré), le numéro/date, l’élève et matricule, le motif, le montant, la devise, le mode et le statut. Une contre-écriture affiche le reçu original comme annulé; elle ne réécrit pas le document émis.

L’affectation de frais à une classe sélectionne les affectations élèves actives de l’année liée à la période, crée les créances et les snapshots de tarif dans une transaction. Les paiements partiels/multiples, le solde, l’idempotence, la correction et les filtres d’export sont couverts par les tests existants.

## Modifications

- `src/billing/infrastructure/sqlite_repository.py` : jointure tenant-scopée du reçu vers paiement, frais et identité élève pour fournir les informations du document.
- `src/presentation/api/routes/billing.py` : reçu PDF A5 lisible et brandé depuis le profil de l’établissement.
- `tests/integration/test_billing_advanced_http.py` : vérifie numéro, élève, motif et montant dans le PDF.
- `tests/integration/test_billing_http.py` : vérifie le type PDF sans dépendre d’une version PDF précise.

Pas de migration. Les essais ont utilisé les bases `:memory:` prévues par les tests.

## Preuves et tests

Lot finance : `test_billing_advanced_http.py`, `test_billing_http.py`, `test_billing_rbac_http.py`, `test_billing_arrears_reminders_http.py`, `test_billing_payments_list_http.py`, `test_billing_assign_class_http.py` — **56 réussis**.

Les tests couvrent paiement total/partiel/multiple, devise incorrecte, échéance, correction et double correction, idempotence même clé/mêmes données, conflit même clé/données différentes, dépassement, reçu PDF, filtres, pagination, affectation de frais et droits de rôles. Quatre avertissements non bloquants : deux avertissements FastAPI/Starlette/OpenTelemetry et deux avertissements de format A5 FPDF.

Le lot ne réalise pas un encaissement par fournisseur externe ni un rapprochement bancaire réel.

## Intégrations : état réel

| Fonction | État vérifié |
|---|---|
| Espèces côté Billing | Opérationnel dans le périmètre des tests; clé d’idempotence, reçu et contre-écriture. |
| Paiement partiel | Opérationnel : un parent peut régler plusieurs versements via un agent finance/caisse. |
| Mobile money / Flutterwave | **Non opérationnel dans Billing.** `record_payment` rejette les méthodes autres que `CASH`; aucun retour fournisseur ne confirme un paiement Billing. La classe Flutterwave a un TODO de vérification webhook et retourne encore un résultat mocké pour cette vérification. |
| Stripe | Classe d’intégration présente, mais aucun branchement du parcours scolaire Billing ni preuve d’un appel réel dans ce lot. |
| Relance d’arriéré | Trace manuelle enregistrée (canal, destinataire, note); le parcours audité n’appelle pas de fournisseur SMS/e-mail. L’interface ne doit pas laisser croire qu’un message est parti. |
| Comptabilité générale | Aucun export ou rapprochement grand livre n’a été démontré dans les tests ciblés. |
| Portail parent | Situation des frais consultable avec vérification du lien parent-enfant; pas de paiement dans le portail. |

Ces limites restent visibles; aucune intégration simulée n’est déclarée en service. L’implémentation d’un fournisseur reste bloquée par la vérification webhook et les décisions d’exploitation (devise, frais, remboursements, rapprochement, secrets et reprise réseau). Les paiements corrigés réouvrent le solde par contre-écriture; le code ne prouve pas le retour matériel d’espèces au payeur.

## Suite financière

1. Confirmer les modes de paiement réellement disponibles dans l’établissement et le circuit de validation/rapprochement.
2. Définir l’état de reçu lors d’un remboursement effectif et le traitement comptable des frais déjà affectés à un élève sorti.
3. Si un fournisseur externe est demandé, compléter la vérification de signature côté serveur et les tests isolés de webhook, rejeu, doublon, mauvais tenant, échec réseau et rapprochement avant d’activer le parcours parent.
4. Distinguer dans l’interface une relance notée manuellement d’une notification effectivement délivrée.

**PHASE 2C — PARTIELLEMENT TERMINÉE : encaissement espèces et reçu améliorés; fournisseur externe non opérationnel**  
**MIGRATION : AUCUNE**  
**BASES UTILISATEUR : INTACTES**  
**COMMIT / PUSH : AUCUN**
