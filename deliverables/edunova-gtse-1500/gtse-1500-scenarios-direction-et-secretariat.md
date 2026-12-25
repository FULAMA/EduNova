# GTSE-1500 — Scénarios Direction et Secrétariat

## GTSE-DS01 Configuration annuelle

DIRECTION/ADMIN crée profile, année draft, timezone, périodes, classes/options/matières, barèmes et policies versionnées. Coordinateur vérifie dates, doublons, affectations teacher/matière; Direction approuve et active. Preuves: versions policy, approver, date, roster counts. Incohérence bloque activation sans état partiel.

## GTSE-ADM01 Candidat → inscrit

Secrétariat crée demande et responsables légaux, vérifie documents et doublons matricule/identité. Dossier incomplet reste en attente avec action; décision d'admission possède reviewer/actor/motif. Accepté crée enrollment et assignment de l'année/classe. Ces états restent distincts. Replay exact ne crée pas un second élève; refus ne crée pas d'inscription active.

## GTSE-ADM02 Réinscription

Importer 1 200 dossiers de retour; preview lignes acceptées/doublons/doc manquants/statut précédent. Approver confirme mapping. Enrollment N+1 est nouveau; année N et affectations passées demeurent. Resume par mêmes batch/row IDs après crash, sans duplication; rapprochement des comptes. Échecs partiels visibles, aucun faux succès global.

## GTSE-ADM03 Transferts et sorties

Entrant: provenance, date d'effet, source, classe cible, revue des ambiguïtés. Sortant: clôture, motif, solde et documents exportés selon policy. Abandon, exclusion, graduation restent des décisions distinctes. Archive ne détruit pas audit.

## GTSE-DS02 Correction

Changement guardian/contact/matricule exige permission, version et audit. Collision matricule même tenant = conflict; étranger ne se révèle pas. Révocation guardian coupe accès futur; ancien reçu selon policy explicite. Stale update ne s'écrase pas.

Daily secretariat: inbox admissions, réinscriptions, transferts, docs, corrections; chaque case owner/status/next action/date. Recherche et export scoped. UI distingue enregistré, validé, inscrit.

Perturbations: doublon, classe pleine, année clôturée, transfert au boundary, mauvais upload, timeout après commit, guardian revoke. Références INC-05/14/17/18/24 dans GTSE incidents.
