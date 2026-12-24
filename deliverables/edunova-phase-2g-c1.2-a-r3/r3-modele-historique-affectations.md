# C1.2-A-R3 — Modèle temporel des affectations proposé

## Canon temporel

Une affectation scolaire est scoped tenant, élève, année et classe. Son intervalle est semi-ouvert `[effectiveFrom,effectiveTo)` : `from <= attendanceDate < to`, borne haute nulle = ouverte. Dates de cours et d'effet sont des dates civiles dans le fuseau IANA obligatoire de l'établissement; horodatages `recordedAt` sont UTC serveur. Le fuseau du navigateur ne décide pas la classe.

Projection minimale : assignmentPeriodId, tenantId, studentId, classId, academicYearId, effectiveFrom/To, recordedAt/By, source/provenance, version, statut, `supersedesId`, motif et approvalRef si rétroactivité. Correction est append-only : conserve fait antérieur et nouvelle assertion (`effectiveAt` métier distinct de `recordedAt`).

## Résolution proposée

À la validation serveur, chercher les affectations du même tenant/élève/année et exiger exactement une affectation validée correspondant à la classe du batch et couvrant la date. Contrôle au même snapshot transactionnel que l'écriture pour arbitrer transfert concurrent. Zéro ou plusieurs affectations, source import incertaine, période/année incohérente : aucune écriture automatique; code typed et revue. Roster offline/current identifie l'élève mais ne prouve pas l'affectation historique. Aucun accès/copie cross-tenant.

## Règles confirmées comme propositions, pas décision métier

Transfert effectif jour D : ancien intervalle se termine à D, nouveau commence à D; nouveau vaut le jour D, sous réserve d'approbation école. Désinscription suit même borne. Transfert intrajournalier : **aucune règle inventée**; revue tant qu'un instant source et règle scolaire ne sont pas fournis. Changement d'année exige intervalle propre. Correction rétroactive ne remappe pas silencieusement une présence existante; elle déclenche revue et éventuelle correction idempotente distincte.

## Vecteurs

| Situation | Résultat proposé |
|---|---|
| Ancienne `[1 sept,15 janv)`, nouvelle `[15 janv,…)`, présence 14 janv | Ancienne admissible si autres règles valides. |
| Même intervalles, présence 15 janv dans ancienne | Refus/revue; nouvelle est seule affectation temporelle. |
| Trou ou chevauchement importé | `HISTORICAL_ASSIGNMENT_MISSING/AMBIGUOUS`; aucune inférence. |
| Transfert intrajournalier sans instant fiable | Revue bloquante. |
| Historique tenant B demandé depuis A | Aucune lecture de B; refus tenant scoped. |

## Fermeture B-06/B-15

Établissements doivent signer fuseau IANA, dates D, transferts, retrait, preuves recevables, historique manquant et traitement intrajournalier. Import legacy doit conserver source, `effectiveAt` et `recordedAt`, rapport de rapprochement approuvé et isoler les ambiguïtés. Tests HIST-T01..T07 planifiés; aucun exécuté. Le code existant d'attendance vérifie actuellement une affectation active classe/année, pas l'intervalle historique à la date : preuve dans `src/academic/application/use_cases/record_class_attendance.py`.
