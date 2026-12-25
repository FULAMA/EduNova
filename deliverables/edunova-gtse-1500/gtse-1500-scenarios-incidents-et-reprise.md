# GTSE-1500 — Incidents et reprise

**Scénarios conçus, non exécutés.**

| ID | Perturbation | Résultat attendu/invariants | Evidence owner |
|---|---|---|---|
| INC-01 | paiement soumis deux fois | un payment/receipt par idempotency; retry original | Ledger Finance |
| INC-02 | versement partiel mal imputé | correction append-only, solde reconcilable | Accountant |
| INC-03 | reçu déjà émis puis erreur | original retained, linked reversal | Finance audit |
| INC-04 | annulation après close caisse | approved adjustment, close snapshot intact | Accountant |
| INC-05 | transfert élève en cours d'année | old interval closes, new starts; past attendance stable | Registrar |
| INC-06 | enseignant remplacé | temporary scoped grant; real actor/history | Direction |
| INC-07 | présence hors ligne | pending local, tenant/owner protected, server receipt after sync | Security |
| INC-08 | sync envoyé deux fois | one attendance record/session | Academic |
| INC-09 | réseau coupé A/B/reply | no partial B; reconcile after uncertain commit | DB |
| INC-10 | serveur s'arrête mid transaction | rollback or receipt after commit; no silent loss | Ops |
| INC-11 | deux utilisateurs changent même note | one version winner, other conflict | Academic |
| INC-12 | correction après bulletin publié | review/new version; original reproducible | Direction |
| INC-13 | délibération relancée | same outcome, no second promotion | Academic |
| INC-14 | accès parent révoqué | future reads denied; previous receipt only per policy | Identity |
| INC-15 | teacher lit autre classe | deny, no roster clue | Security |
| INC-16 | cross tenant access | no foreign row/file/export/job/event | Security |
| INC-17 | doublon élève | quarantine or approved exact match, no silent merge | Secretariat |
| INC-18 | année clôturée | block or explicit authorized reopen; preserve reports | Direction |
| INC-19 | backup corrompu | reject checksum, preserve source, alert | Ops |
| INC-20 | restauration environnement distinct | isolated DB, manifest/count/tenant verify | Ops |
| INC-21 | provider notification fails | classify transient/unknown; no false delivery/purge | Ops |
| INC-22 | téléphone perdu | revoke device/permit, safe recovery, no other-user queue | Security |
| INC-23 | compte admin compromis | revoke, incident timeline, credential/key rotation policy | Security |
| INC-24 | import incoherent | quarantine source/reason; resume idempotent | Migration |
| INC-25 | panne prolongée serveur | pending/unknown clear, recovery without duplicate, RTO/RPO | Ops |

Common invariants: no duplicate effect; no tenant leakage; no silent mutation/loss; no false saved/paid/published; actor trace; immutable receipt and published snapshot; safe recovery; no purge absent D2.
