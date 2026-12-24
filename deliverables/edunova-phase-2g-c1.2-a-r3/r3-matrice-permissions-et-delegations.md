# C1.2-A-R3 — Permissions et délégations proposées

## Modèle d'autorisation

Une décision d'accès exige simultanément membership active, tenant dérivé de session, permission d'action, scope (classe/année/période/date) et, le cas échéant, délégation active. Le titre/role de membership seul n'accorde pas la capability. L'autorité est revalidée dans la transaction au point de sérialisation. Aucun tenant ou originalActor venant du client n'est autoritatif.

Capabilities candidates : `attendance.offline.issue`, `attendance.batch.submit`, `attendance.review.submit`, `attendance.review.read`, `attendance.review.recommend`, `attendance.review.approve`, `attendance.correction.execute`, `attendance.history.read`, `permissions.manage/delegate`.

| Profil | Opérer/émettre | Soumettre/consulter revue | Reviewer | Approver | Corrector | Admin permissions |
|---|---|---|---|---|---|---|
| Enseignant affecté | Oui dans scope validé | Son lot, transmettre | Conditionnel, hors conflit formel de soi-même | Non sur sa demande | Courant/période ouverte seulement si autorisé | Non |
| Secrétariat | Conditionnel permission explicite | Préparer/transmettre, lire selon scope | Délégation distincte | Non par défaut | Non par défaut | Non |
| Direction | Conditionnel membership/scope | Oui | Si grant reviewer | Oui, sauf auto-approbation | Seulement capability distincte | Conditionnel aux règles existantes |
| Administrateur technique | Non par rôle seul | Support minimum tracé | Non par rôle seul | Non par rôle seul | Non par rôle seul | Oui technique, sans octroi implicite métier |
| Comptable / Caissier | Non | Non | Non | Non | Non | Non |
| Parent / Élève | Aucun droit workflow; portails existants hors périmètre | Non | Non | Non | Non | Non |

## Responsabilités distinctes

`originalActorId` ne change jamais. Conserver séparément `reviewSubmitterId`, `reviewerId`, `approverId`, `correctionActorId`, acteur effectif, permission/scope évalués, motif et timestamps serveur. Reviewer recommande; approver décide; corrector exécute. L'approbation n'écrit pas de présence. La séparation approver/corrector est exigée lorsque deux personnes habilitées sont disponibles; aucune exception mono-personne n'est active tant que CTO et établissement ne l'ont pas signée.

## Délégation

Chaque grant : grantId, tenant, grantor/grantee, action précise, scope classe/année/période/date, `startsAt`, `expiresAt`, `revokedAt`, raison, version et audit. Non auto-délégable, non chaînable, jamais plus large que les droits du grantor. Revocation/expiry concurrente doit être sérialisée et réévaluée au commit. Permission read ≠ recommend ≠ approve ≠ correct. Le support technique ne se donne pas un rôle métier.

## Preuves nécessaires

Tests planifiés : cas positifs/hors-scope pour chaque cellule; cross-tenant; double rôle; approbation par auteur/reviewer refusée; grant expiré/révoqué avant commit; grantor désactivé; permission retirée concurrente; correcteur distinct; preuve qu'un refus ne modifie aucun batch/présence. Aucun de ces essais n'a été exécuté dans R3. Décisions métier B-02/B-08/B-09 restent ouvertes.
