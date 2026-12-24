# EduNova — Phase 2E : délibération et progression

**Branche :** `codex/adr-002-003-004-implementation`  
**Périmètre :** délibération de période, décision annuelle, promotion, redoublement, transfert et clôture.  
**Règle appliquée :** les décisions de passage propres à une école restent humaines tant que leurs critères n’ont pas été validés par le propriétaire métier.

## Cartographie du comportement réel

Le code contient deux flux liés mais distincts :

1. La délibération de période (`PrepareDeliberation`) calcule une décision depuis le dossier académique validé. Elle reprend le snapshot de politique du dossier lorsqu’il existe. En son absence, elle utilise la politique historique par défaut. Le résultat n’est pas une décision annuelle de promotion.
2. La décision annuelle (`ManageAnnualReviews`) est préparée par un utilisateur avec un motif obligatoire de 1 à 1 000 caractères. Elle référence les versions de chaque dossier de période, doit être validée, et les dossiers sources sont relus à la validation puis à l’application de la promotion.

La préparation annuelle exige une année source clôturée, un calendrier, toutes ses périodes clôturées, un dossier académique validé par période et une affectation correspondant à l’année. La promotion exige une décision annuelle validée `ADMITTED`, une affectation et une inscription source actives et cohérentes, une année cible active postérieure, une classe cible active et, lorsque la classe a des options actives, le choix d’une option.

La simulation E2E a mis en évidence que la transaction créait le couple cible sans clôturer l’affectation de l’année source. Cela laissait deux affectations actives et bloquait le profil du portail élève après la promotion. La transaction ferme désormais l’affectation source, crée l’affectation cible et l’inscription cible, puis écrit l’audit. Elle conserve l’inscription source comme historique de son année; le modèle d’inscription n’a pas d’état « promu ». Une relance retrouve le couple lié au même audit, même si l’affectation source est déjà fermée. Le test confirme qu’un seul couple cible existe après deux appels identiques.

## Scénarios vérifiés

Les tests concernés utilisent une base `:memory:` ou un fichier `tmp_path` jetable :

| Scénario | Résultat observé | Preuve |
|---|---|---|
| Préparer la décision annuelle avant validation, puis tenter une promotion | Promotion refusée avant validation; acceptée après validation si les sources sont toujours identiques | `tests/integration/test_annual_reviews_http.py::test_annual_review_can_be_prepared_validated_and_used_for_promotion` |
| Relancer la promotion après réussite | Même affectation renvoyée; une seule inscription cible et une seule trace de promotion | Même test; audit `student_annual_promotion_audit` |
| Échec entre l’écriture de l’inscription cible et celle de l’affectation | L’insertion forcée échoue; transaction annulée, aucune inscription/affectation cible ni trace partielle | `test_promotion_rolls_back_target_enrollment_when_assignment_insert_fails` |
| Année source ouverte ou dossier de période manquant | Préparation refusée | `test_annual_review_requires_complete_closed_year` |
| Modification d’un dossier après préparation/validation | Décision annuelle périmée refusée; une nouvelle décision est requise | `test_changed_record_requires_a_new_annual_review` |
| Classe cible partiellement préexistante | Refus pour éviter un couple inscription/affectation incohérent | `test_promotion_rejects_a_preexisting_partial_target` |
| Couple cible déjà cohérent | Réutilisation idempotente du couple et conservation de l’audit | `test_promotion_reuses_a_matching_preexisting_target_pair` |
| Décision de période consultée puis préparée | La lecture seule ne crée pas de décision; la préparation est persistée; le résultat reprend la version du dossier | `tests/integration/test_deliberation_http_semantics.py::test_get_deliberation_is_read_only_and_post_prepares_it` |
| Dossier validé sans résultats de matière | Aucune délibération vide n’est créée | `test_empty_validated_record_cannot_generate_deliberation` |

Le premier lot de progression (`test_annual_reviews_http.py`, `test_apply_student_promotion.py`, `test_deliberation_http_semantics.py`, `test_deliberation_save_idempotency.py`, `test_deliberation_concurrency_multiprocess.py` et `test_report_cards_http.py`) a donné **40 réussis, 2 avertissements**. Après correction de la clôture d’affectation et du branchement de repository utilisé par la saisie des notes, la régression annual review + promotion + E2E a donné **17 réussis, 2 avertissements**; le seul E2E relancé ensuite a aussi réussi (**1 réussi, 2 avertissements**). Les avertissements sont les dépréciations Telemetry/OpenTelemetry et Starlette/httpx du client de test.

## Anomalies et limites

| ID | Gravité | Constat et preuve | Impact | Suite nécessaire |
|---|---|---|---|---|
| PROG-10 | Élevée — corrigée | Avant correction, `promote_with_assignment_atomically` insérait la cible sans fermer l’affectation source; `GetStudentPortalProfile` refusait alors deux affectations actives. La simulation E2E l’a reproduit. | Après une promotion réussie, le portail élève pouvait perdre l’accès à son profil et à ses bulletins. | L’affectation source est fermée dans la même transaction. Le test vérifie le statut source, l’idempotence, les inscriptions conservées et la lecture du bulletin par l’élève. |
| PROG-01 | Élevée | Les décisions annuelles disponibles sont `ADMITTED`, `CONDITIONAL`, `FAILED`; `ApplyStudentPromotion` n’accepte que `ADMITTED`. `DeliberationDecision` et `apply_student_promotion.py`. | Une décision conditionnelle ou d’échec ne dispose pas d’un parcours annuel spécialisé. | Faire confirmer les décisions, conditions et autorités par cycle/niveau avant de modéliser les cas. |
| PROG-02 | Élevée | Aucun use case/endpoint de redoublement explicite n’a été trouvé. | Le personnel doit réinscrire manuellement un élève; impossible de prouver l’application de la décision `FAILED`. | Décider si la classe est choisie par le conseil ou la direction, et si le redoublement est une réinscription ou un flux distinct. |
| PROG-03 | Élevée | L’année cible doit être active et postérieure, mais le code ne requiert pas que ce soit l’année immédiatement suivante. | Une promotion peut sauter une année si l’appelant choisit une cible ultérieure. | Valider si les passages multi-annuels ou les corrections rétroactives sont permis. Ne pas imposer une séquence sans règle confirmée. |
| PROG-04 | Moyenne | La préparation exige que toutes les périodes du calendrier soient clôturées et qu’un dossier validé existe pour chacune. | Un élève sans résultat pour une période ne peut être délibéré même si l’établissement autorise une exception. | Définir les motifs de dispense et l’autorité qui les valide avant d’ajouter une exception. |
| PROG-05 | Moyenne | Le système enregistre la décision et son motif, mais ne modélise pas procès-verbal, participants, quorum ou publication au conseil. | La traçabilité couvre l’application logicielle, pas l’intégralité d’une procédure institutionnelle. | Confirmer les exigences d’archivage et de publication du conseil. |
| PROG-06 | Moyenne | Aucun traitement par lot n’est disponible; promotion individuelle seulement. | Fin d’année répétitive; pas de reprise orchestrée multi-élèves ni de rapport des échecs. | Concevoir un lot reprenable par élève, avec résultat durable et audit, après définition du comportement d’échec partiel. |
| PROG-07 | Moyenne | Les tests d’idempotence et de concurrence existent au niveau délibération/promotion, mais ne démontrent pas un lot de plusieurs élèves. | Une concurrence de lots pourrait introduire des conflits de reprise ou d’ordre. | Définir et tester l’orchestration lorsque le lot est spécifié. |
| PROG-08 | Moyenne | Les changements après clôture sont inégalement verrouillés dans plusieurs modules (cf. anomalies CYC-03, CYC-11). | Une correction post-clôture peut invalider une décision ou un bulletin. | Définir une procédure globale de révision/réouverture avec rôle, motif, versions et audit avant d’unifier les contrôles. |
| PROG-09 | Faible à moyenne | La promotion vérifie classe active et option, mais pas capacité de classe ni équivalence de niveau. | Surcharge ou affectation à un niveau inattendu reste possible selon les données de cible. | Faire confirmer capacité et progression par niveau; ne pas déduire une hiérarchie des noms de classe. |

## Décisions métier à obtenir

1. Quelles décisions annuelles sont autorisées par cycle et à quel rôle revient leur validation ?
2. Une décision `CONDITIONAL` autorise-t-elle une inscription/promotion, et quelles conditions doivent ensuite être levées ?
3. Comment le redoublement doit-il créer l’inscription et l’affectation, et qui choisit la classe ?
4. Une promotion peut-elle cibler une année autre que la suivante ?
5. Quelles exceptions sont permises quand une période ou un résultat manque ?
6. Quelle procédure formelle permet de corriger un résultat, une délibération ou un bulletin après clôture ?
7. Faut-il conserver des participants, un procès-verbal ou une publication de conseil en plus du motif et de l’audit actuels ?

## Statut

La phase documente les règles non résolues et corrige l’invariant de progression prouvé par la simulation. Aucun critère de réussite, redoublement, dérogation ou réouverture n’a été inventé. Aucun changement de schéma ni migration n’a été nécessaire.

**PHASE 2E — TERMINÉE POUR LES CORRECTIONS SÛRES; redoublement et règles de progression restent à définir**  
**MIGRATION : AUCUNE**  
**BASES UTILISATEUR : INTACTES**  
**COMMIT / PUSH : AUCUN**
