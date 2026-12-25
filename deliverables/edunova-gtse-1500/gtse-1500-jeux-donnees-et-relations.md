# GTSE-1500 — Jeu de données et relations

**Seed déterministe GTSE1500-v1 / EDU-1500-SYNTH.** Fictif uniquement, domaine example.test, IDs stables; jamais de base persistante utilisateur.

| Entité | Tenant A | Tenant B | Invariant |
|---|---:|---:|---|
| Élèves | 1 500 | 420 | A: 12 niveaux × 5 classes × 25 |
| Classes | 60 | 20 | tenant + niveau + année |
| Enseignants | 80 | 24 | compte individuel + affectation datée |
| Personnel administratif | 25 | 8 | compte et capabilities/scopes |
| Responsables légaux | 1 650 liens | 450 liens | A: 1350 élèves ×1 +150 ×2 |
| Comptes élèves | 750 activés, 750 sans | 180 activés, 240 sans | activation non automatique |
| Matières/options | 18 / 3 | 12 / 2 | catalogue par tenant |
| Années/périodes | 2 années, 3 périodes/an | idem | dates et timezone explicites |
| Charges | environ 4 500 | environ 1 260 | 3 frais/élève dans l'échantillon |
| Transactions | 4 000 + corrections synthétiques | 1 000 | devise explicite, keys uniques |

Distribution des 25 personnels A: 2 ADMIN, 3 DIRECTION, 5 SECRÉTARIAT, 3 COMPTABLE, 4 CAISSIER, 2 RH, 3 coordinateurs académiques, 1 responsable finance, 1 support/IT, 1 communication. Personas à mapper aux vrais rôles; un intitulé ne crée pas une permission. Huit remplacements bornés sont répartis parmi les 80 enseignants.

Les matricules sont uniques dans un tenant et peuvent exister dans l'autre. Relations guardian multi-enfant seulement selon policy. Le seed nominal cohérent est séparé d'un lot d'anomalies/quarantaine (2% dossiers incomplets, 1% doublons candidats). Une importation n'infère ni année d'inscription, ni taux FX, ni classe manquante.

Manifest: schema/seed version, tenant, counts, hashes et relations attendues. Invariants: enrollment references same-tenant year/class; assignment interval valid; payment/allocation/charge same tenant and currency; report snapshot ties to policy/version.
