# Portage sécurisé du cycle de vie des inscriptions

## Décision d'architecture

Le portage de la PR #24 ne doit pas être fusionné en l'état. Le modèle `enrollments` ajouté par cette branche coexiste avec `student_assignments`, déjà utilisé par les listes de classe et les traitements de présence. Une inscription peut donc exister dans le nouveau registre sans apparaître dans les écrans et traitements opérationnels qui lisent les affectations d'élèves.

**Condition bloquante : établir une source de vérité unique ou une synchronisation transactionnelle explicite.** Une simple synchronisation dans la route HTTP n'est pas acceptable : elle laisserait une fenêtre d'incohérence en cas d'échec entre deux écritures.

## Défauts et risques constatés

1. **Double registre métier** — `enrollments` conserve l'historique et les transferts, tandis que `student_assignments` pilote encore des usages opérationnels. Aucun pont transactionnel n'est démontré dans la PR #24.
2. **Transfert non atomique** — `TransferEnrollment.execute` sauvegarde d'abord l'ancienne inscription clôturée, puis crée la nouvelle. Une exception entre les deux écritures peut laisser l'élève sans inscription active.
3. **Version de migration** — la PR #24 propose `052`, également utilisée par la PR #29. Si les deux lots sont conservés, la migration d'inscription doit recevoir un numéro libre après stabilisation de la séquence (prévision : `053` si la migration enseignant conserve `052`).
4. **Migration destructive à contrôler** — la reconstruction de la table `enrollments` doit être testée sur une base contenant des données historiques, des index, des triggers et les contraintes multi-tenant. Le test d'une base vide ne suffit pas.
5. **Statuts croisés** — suspension/sortie d'un élève, clôture d'une inscription et clôture d'une affectation de classe doivent rester cohérentes, sans réactiver automatiquement un élève diplômé ou retiré.

## Contrat cible

- Une inscription active doit apparaître dans le roster de la classe, les présences et les contrôles d'accès enseignant.
- Un transfert interne doit clôturer l'ancien rattachement et créer le nouveau dans **une seule transaction**.
- Un transfert externe doit clôturer le rattachement local et conserver la destination, la date et le motif.
- Toute opération est tenant-scoped, autorisée par rôle, idempotente lorsque prévu et auditée.
- Les historiques ne sont jamais supprimés pour corriger une erreur ; une opération compensatrice doit être tracée.

## Tests d'acceptation obligatoires

1. Créer une inscription et vérifier que l'élève apparaît immédiatement dans le roster et la liste de présence de la classe.
2. Transférer l'élève et vérifier que l'ancienne classe ne le voit plus et que la nouvelle le voit, sans double présence.
3. Injecter une erreur entre les écritures d'un transfert et vérifier le rollback complet.
4. Refuser une seconde inscription active pour le même élève et la même année.
5. Refuser les opérations inter-tenant et les rôles non autorisés.
6. Vérifier l'historique, les motifs, les dates et les événements d'audit.
7. Migrer une base représentative issue de la version 051 et vérifier intégrité, contraintes, index et conservation des lignes.
8. Tester suspension, réactivation, retrait et diplomation en relation avec les inscriptions et affectations.

## Périmètre du portage

- Conserver les évolutions métier utiles de la PR #24 : statuts d'élève, inscriptions, transfert, retrait/diplomation, rejet motivé des délibérations et audit paginé.
- Exclure les commits UI de la PR #24 : ils recoupent la PR #26.
- Conserver séparément les améliorations de clôture des obligations financières après vérification des règles de paiement et des contre-écritures.
- Renuméroter la migration et tester la chaîne complète avec la migration enseignant.

## Critère de sortie

Aucune fusion tant que les tests d'intégration roster-présence, transfert atomique, isolation multi-tenant et migration sur données existantes ne sont pas verts.