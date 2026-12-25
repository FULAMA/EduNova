# GTSE-1500 — Cadrage et modèle d'établissement

**Date/version : 2026-12-25 UTC.** Référentiel d'acceptation proposé, ni test exécuté ni certification.

## Modèle fictif

Umoja-1500: 1 500 élèves, 80 enseignants, 25 personnels administratifs; 12 niveaux paramétrables, 5 classes par niveau, 25 élèves par classe en moyenne. Options/filières choisies selon politique locale; 18 matières dans le seed. Tenant Kivu-420 indépendant pour les tests d'isolation. Les noms de cycles/calendriers ne prétendent pas représenter toute école congolaise; D1 règle le modèle local.

## Relations métier

Tenant owns students, guardians, classes, catalogues, staff and policies. Membership grants a user capability within a tenant/scope. Student has separate applications, enrollments by year and effective assignments by class/date. Guardian-child relation is verified and scoped. Teacher assignment links tenant/year/class/subject/actor/dates. Attendance points to assignment effective on the attendance date. Grade belongs to assessment/policy version. Charge is a debt; payment is a money movement; allocation associates them; receipt is immutable evidence. Report card is a snapshot of validated deliberation and policy.

Tenant scopes every entity, file, search, job, export and backup. Financial and academic corrections append history; no silent deletion. A current roster is not proof of historical assignment. Different currencies are not summed absent documented FX rate/date/source.

## Policies

Each school configures year/date zone, class/options, grading/promotion, fees, currency, guardians, notifications, payroll and retention. Each policy carries tenant, version, effective dates, approver and operation snapshot. No universal grading formula, fee, payroll rule or calendar is assumed.
