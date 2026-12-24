# EduNova — Rapport CTO final de Phase 2

**Référence de travail :** `E:\EduNova-adr-implementation`, branche `codex/adr-002-003-004-implementation`, HEAD initial `23baf6e`.  
**Portée :** cycle scolaire et validations ciblées décrites dans les rapports 2A à 2F.  
**Statut Git :** les changements préexistants ont été conservés; aucun commit, push, merge ou rebase.

## Verdict CTO

EduNova couvre maintenant un parcours synthétique cohérent depuis la création d’un dossier élève jusqu’à la promotion individuelle, avec frais et versements, présence, notes, consolidation, bulletin, décision annuelle validée et portail élève. Ce parcours a été exercé sur une base isolée.

**Le produit n’est pas encore démontré comme un ERP scolaire complet utilisable sans assistance dans tous les établissements.** La candidature et ses pièces ne sont pas modélisées; le redoublement et les promotions en lot manquent; les critères annuels sont encore saisis par un humain et varient selon les écoles; les paiements Flutterwave/mobile money, les notifications et le rapprochement ne sont pas opérationnels dans le flux vérifié. Les permissions et les comportements post-clôture ne sont pas vérifiés exhaustivement sur chaque module.

Verdict de mise en service pour une vraie école : **utilisable sur plusieurs opérations quotidiennes ciblées après configuration et accompagnement initial, mais pas prêt à être présenté comme une solution tout-en-un complètement validée**. Ne pas annoncer le paiement externe, la candidature, le redoublement ni la promotion de masse comme disponibles.

## État initial et corrections

L’audit 2A a établi que plusieurs services fonctionnaient isolément, mais qu’aucun test unique ne traversait le cycle. Il a également identifié des ruptures entre inscription/affectation, les sorties et la progression, ainsi que les connecteurs simulés.

Corrections sûres appliquées sans imposer de règles scolaires nouvelles :

- Activation d’une affectation séparée bloquée sans inscription active correspondante pour le même tenant, élève, année et classe.
- Reçu PDF enrichi avec identité établissement/tenant, élève, matricule, frais, versement et statut; les reçus annulés restent identifiables.
- Snapshot d’un nouveau bulletin enrichi avec les renseignements existants tenant-scopés et le nom de matière; une classe ambiguë n’est pas inventée.
- Promotion individuelle : fermeture atomique de l’affectation source, couple inscription/affectation cible, trace d’audit et rejeu idempotent. L’inscription source reste dans son année d’origine; le modèle ne propose pas d’état « promu ».
- Dépendance du repository élève reliée au conteneur transmis à `create_app`, pour que la saisie d’une note retrouve le même élève et affectation dans le contexte applicatif de l’établissement.
- Simulation intégrée jetable couvrant l’essentiel du parcours jusqu’au bulletin consulté par l’élève et la promotion.

Les fichiers et preuves par étape figurent dans [Phase 2A](phase-2a-audit-cycle-scolaire.md), [2B](phase-2b-fondations.md), [2C](phase-2c-finance-scolaire.md), [2D](phase-2d-pedagogie.md), [2E](phase-2e-deliberation-progression.md) et [2F](phase-2f-validation-e2e.md).

## Règles comprises et décisions encore ouvertes

Invariants prouvés par le code et les tests : portée tenant sur les opérations testées, création atomique d’inscription/affectation, validation de version des notes/dossiers, paiement cash idempotent, consolidation transactionnelle, bulletin versionné et accès parent/enfant tenant-scopé sur les routes exercées, décision annuelle traçable et promotion individuelle atomique.

Décisions produit nécessaires avant d’aller plus loin :

- statuts de candidature, pièces, approbateurs et conditions avant inscription;
- règles annuelles par cycle/niveau, décision conditionnelle, redoublement et équivalence de classe;
- capacité de classe et effet d’un transfert sur les résultats déjà enregistrés;
- corrections/réouverture d’une année clôturée;
- modes de paiement, remboursement et rapprochement réellement requis;
- présence journalière ou par séance, et contenu détaillé attendu sur le bulletin.

Aucun seuil académique, critère de redoublement, autorité de conseil ou exception n’a été inventé.

## État fonctionnel des scénarios

| Scénario | État | Conclusion |
|---|---|---|
| Parcours normal élève | **PARTIAL** | Parcours opérationnel synthétique réussi à partir de la création de l’élève; pas de candidature. |
| Paiement partiel et doublon | **PASS ciblé** | Paiements partiels, solde, reçus et idempotence cash testés. |
| Changement de classe | **PARTIAL** | Mutation atomique et historique couverts; effets sur notes/présences en cours de période à valider. |
| Redoublement | **FAIL** | La promotion refuse une décision autre que `ADMITTED`; workflow de répétition absent. |
| Transfert externe | **PARTIAL** | Sortie/provenance testées; transfert interétablissement avec arrivée et reprise complète non démontré. |
| Promotion en lot | **FAIL** | Pas d’API/worker de lot; rollback unitaire de promotion prouvé. |
| Isolation intertenant | **PASS ciblé** | Cas ciblés d’identifiants étrangers refusés; pas de couverture exhaustive endpoint par endpoint. |
| Correction après validation | **PARTIAL** | Motif, version et audit présents; orchestration de reconsolidation/republication non complète. |
| Année clôturée | **PARTIAL** | Clôture et interdiction de réouverture présentes; règles de correction post-clôture non uniformes. |

## Scoring sur 100

Méthode : note d’audit du dépôt fondée sur les comportements démontrés, non sur la présence d’un écran ou d’une route. Les capacités manquantes, simulations et limites d’implémentation abaissent la note. Les critères restent indépendants; ils ne forment pas une certification de production.

| Critère | Note | Preuves positives | Défauts persistants |
|---|---:|---|---|
| Complétude du cycle | 55 | Parcours intégré jusqu’à promotion individuelle. | Candidature, redoublement, transfert externe complet et promotion en lot absents. |
| Cohérence métier | 70 | Lien inscription/affectation renforcé; source promotion fermée; validations de versions. | Clôture et correction non uniformes; progression et décisions par cycle non configurées. |
| Fiabilité financière | 78 | Paiements partiels, idempotence, reçus et contre-écriture testés. | Paiements externes, remboursement réel et rapprochement non démontrés. |
| Fiabilité pédagogique | 72 | Notes/consolidation/bulletin dans E2E, snapshot contextualisé et correction versionnée. | Détail d’examens sur bulletin et politiques legacy restent des limites. |
| Gestion des données | 80 | Tenant-scoping, historiques et écritures transactionnelles sur opérations clés. | Statut de l’inscription source après fin d’année et orchestration de correction à clarifier. |
| Interopérabilité | 50 | Contrats locaux et outbox existent. | Connecteurs du cycle réels, délivrance et reprise d’événements non démontrées. |
| Sécurité | 81 | Rôles côté backend et cas multi-tenant ciblés; dépendance du repository corrigée. | Vérification exhaustive des permissions de tous les modules non faite. |
| Expérience utilisateur | 58 | Aide d’ordre des opérations sur l’écran années/inscriptions et parcours API intégré. | Aucun test utilisateur terrain; mobile et scénarios complets par rôle non validés. |
| Automatisation | 44 | Paiements idempotents et promotion unitaire reprenable par rejeu. | Pas de candidature, notifications délivrées ni batch de promotion. |
| Couverture des tests | 86 | Suite ciblée étendue, concurrence, transactions, E2E synthétique et tests frontend de l’écran touché. | Pas de suite complète de produit, E2E navigateur global ou vérification prestataire réel. |

## Tests et exécution

Les rapports de phases donnent les lots exécutés : 2A (79), 2B (49 backend et 23 frontend), 2C (56), 2D (26), 2E (40), auxquels s’ajoutent le parcours E2E, les régressions ciblées et le test frontend d’inscriptions (23). Ces nombres recouvrent parfois les mêmes tests et ne doivent pas être additionnés comme des tests uniques.

**Résultat final du lot backend complet : 170 réussis, 0 échec, 4 avertissements en 420,57 secondes.** Le premier passage avait 169 réussis, 1 échec d’assertion devenu obsolète après fermeture de l’affectation source; l’attente a été mise à jour et le lot complet a ensuite réussi. Les avertissements concernent les dépréciations `opentelemetry._logs`/`starlette.testclient` et le format A5 de fpdf.  
**Ruff sur les fichiers modifiés de cette correction : OK.**  
**Frontend `EnrollmentsPage.test.tsx` : 23 réussis.**

## Intégrations et limites externes

- **Espèces :** testées dans Billing.
- **Flutterwave/mobile money :** vérification webhook encore simulée/TODO, Billing n’accepte pas de retour externe opérationnel; pas de paiements réels envoyés.
- **Notifications :** trace de relance manuelle; aucun envoi réel prouvé par ce parcours.
- **Comptabilité/rapprochement :** aucun rapprochement grand livre réel démontré.
- **Données pédagogiques :** un bulletin ne recrée pas les notes détaillées absentes du dossier académique.

## Protections et état de dépôt

Toutes les simulations exécutées utilisent des bases temporaires dédiées. Aucune migration n’a été exécutée sur une base existante et aucune migration n’a été ajoutée dans ces corrections. La branche `main`, les bases utilisateur et les secrets locaux n’ont pas été modifiés. Les changements préexistants non commis ont été préservés.

**COMMIT / PUSH : AUCUN**  
**PHASE 2 : PARTIELLEMENT VALIDÉE; suite backend ciblée verte, décisions métier ouvertes**
