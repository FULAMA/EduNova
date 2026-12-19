# Lot 1 — Cohérence du cycle de vie scolaire

Date : 2026-12-14  
Branche : `dev/edunova-completion-2026-12-14`  
Périmètre : inspection en lecture seule du parcours étudiant, des inscriptions et des affectations.

## 1. Constat

EduNova possède deux modèles persistés qui décrivent une partie du même parcours :

- `enrollments` : inscription par année/classe, provenance, retrait, diplomation et transfert interne/externe.
- `student_assignments` : affectation annuelle avec brouillon, activation, clôture, annulation et passage après délibération.

Ils ne sont pas synchronisés et ne sont pas utilisés de manière équivalente.

## 2. Source effectivement consommée par les modules

Les recherches dans le code montrent que :

- présence/roster vérifie et liste les affectations actives dans `student_assignments`;
- le tableau de bord de direction lit `student_assignments`;
- plusieurs requêtes de facturation filtrent les élèves via `student_assignments`;
- les opérations de passage de classe utilisent `student_assignments`;
- le dépôt `SQLiteEnrollmentRepository` et les routes `/enrollments` utilisent `enrollments`, mais aucun autre module métier courant n'a été trouvé consommant cette table.

## 3. Risque critique

Le transfert interne exposé par `POST /enrollments/{id}/transfer` clôture une ligne dans `enrollments` et en crée une autre. Il ne met pas à jour `student_assignments`.

Le système peut donc afficher un transfert réussi tout en conservant l'ancienne classe dans les modules de présence, de facturation et de pilotage. C'est une incohérence de source de vérité.

## 4. Différences fonctionnelles

| Capacité | enrollments | student_assignments |
|---|---|---|
| Année scolaire / classe | Oui | Oui |
| Brouillon avant activation | Non | Oui |
| Option/filière | Non | Oui |
| Transfert interne historisé | Oui | Non |
| Transfert externe avec provenance | Oui | Non |
| Passage après délibération | Non | Oui |
| Consommé par présence/facturation | Non identifié | Oui |
| Clôture / retrait | Oui | Clôture générique |
| Motif et auteur de transfert | Partiel | Absent |

## 5. Décision d'architecture recommandée

Ne pas ajouter de troisième modèle et ne pas synchroniser naïvement les deux tables.

À court terme :
1. considérer `student_assignments` comme la source opérationnelle de l'affectation active, car les modules courants la consomment déjà;
2. concevoir le transfert interne dans ce même agrégat, avec clôture de l'affectation source et création de l'affectation cible dans une transaction atomique;
3. conserver un historique explicite du transfert : classe source/cible, option source/cible, date effective, motif, auteur et références des affectations;
4. traiter les inscriptions historiques `enrollments` comme un modèle legacy à migrer progressivement, sans suppression ni migration destructive;
5. définir ensuite un parcours de transfert externe qui ferme l'affectation active, historise la provenance et applique la transition du statut élève selon les règles validées.

Avant d'implémenter ce contrat, vérifier les usages historiques et définir une stratégie de réconciliation des deux tables. Aucune donnée existante ne doit être modifiée automatiquement.

## 6. Incohérence d'autorisation repérée et correction appliquée

Initialement, les routes `/enrollments` autorisaient ADMIN et DIRECTION, tandis que les routes `/student-assignments` et `/academic-years` étaient ADMIN uniquement. L'écran Inscriptions consomme ces dernières routes : le périmètre DIRECTION ne pouvait donc pas accomplir le parcours affiché.

Correction appliquée dans ce lot :
- les routes de lecture, création, activation, clôture et promotion des années/affectations autorisent désormais ADMIN et DIRECTION;
- la matrice de permissions frontend et le menu latéral exposent Inscriptions à DIRECTION;
- un test HTTP vérifie la création/activation d'une année, la création/activation d'une affectation et la lecture de l'historique pour DIRECTION;
- les rôles enseignants restent refusés (403).

Validation ciblée : 10 tests backend réussis, Ruff réussi; 13 tests frontend de permissions/navigation réussis. Les rôles de configuration des catalogues académiques restent ADMIN uniquement.

## 7. Tests existants

Des tests HTTP couvrent déjà :
- création d'inscription et refus des doublons actifs;
- transfert interne dans `enrollments` et provenance;
- rollback atomique du transfert d'inscription;
- création/activation/clôture d'affectation;
- unicité de l'affectation active par élève et année;
- promotion idempotente et contrôle de délibération;
- isolation tenant.

Ces tests ne prouvaient pas initialement la cohérence entre les deux modèles. Le correctif du 14/12/2026 ajoute maintenant une vérification transverse sur les transferts internes et externes.

## 8. Implémentation des transferts synchronisés

Le endpoint existant `POST /enrollments/{id}/transfer` conserve son contrat, avec le champ optionnel `new_option_id`, et exige désormais :

- une seule affectation opérationnelle ACTIVE pour l'élève et l'année;
- une classe source identique entre l'inscription et l'affectation;
- un auteur authentifié;
- une option cible compatible avec la classe cible (l'option source est conservée si elle reste compatible).

Le dépôt SQLite applique dans une transaction unique pour un transfert interne :
1. clôture de l'inscription source avec le statut `INTERNAL_TRANSFER`;
2. clôture de l'affectation opérationnelle source;
3. création de l'inscription cible ACTIVE;
4. création de l'affectation opérationnelle cible ACTIVE.

Le transfert externe est également synchronisé dans une transaction unique :
1. clôture de l'inscription source avec le statut `TRANSFERRED` et conservation de la provenance;
2. clôture de l'affectation opérationnelle active;
3. aucune affectation active cible n'est créée.

Les conflits de source absente, multiple ou divergente renvoient HTTP 409. Une erreur SQL lors de la création de l'affectation cible interne annule aussi les changements déjà effectués dans la transaction. Le transfert externe annule les deux clôtures si l'une échoue.

Tests ajoutés/actualisés :
- le test HTTP vérifie le refus sûr d'un transfert sans affectation active;
- le test HTTP vérifie les deux historiques après un transfert réussi;
- le test HTTP enchaîne un transfert interne puis un transfert externe et vérifie les statuts des deux historiques;
- un test de dépôt provoque volontairement un échec SQL à l'insertion de l'affectation cible et vérifie le rollback complet des deux modèles.

Validation ciblée au 14/12/2026 : 28 tests réussis sur quatre modules d'intégration (cycle de vie HTTP, dépôt SQLite, années/affectations, affectations enseignants), Ruff sans erreur sur les fichiers Python modifiés, Mypy sans erreur sur les trois modules applicatifs/API vérifiés, et `git diff --check` réussi. Le contrôle `ruff format --check` signale des fichiers historiques déjà non conformes au formatage global; aucun reformatage massif n'a été appliqué afin de préserver les modifications préexistantes. Aucun schéma ou fichier de migration n'a été modifié et aucune base existante n'a été ouverte pour migration.

## 9. Limites restantes

- L'interface React actuelle ne présente pas encore un formulaire de transfert interne/externe complet; le correctif porte sur le contrat API et sa cohérence transactionnelle.
- Les données historiques déjà divergentes ne sont pas réconciliées automatiquement. Il faut un rapport de détection et une procédure de correction contrôlée.
- La transition du statut global de l'élève après transfert externe reste à spécifier séparément; la clôture de l'affectation le retire déjà des listes opérationnelles qui consomment les affectations actives.

## 10. Garde-fous

- Ne pas toucher à `main` ni au dépôt historique.
- Ne pas appliquer de migration à une base existante sans sauvegarde, plan de retour arrière et validation explicite.
- Ne pas supprimer les tables ni réécrire l'historique.
- Ne pas déclarer le transfert fiable avant les tests transverses présence/facturation/roster.
- Aucun commit, push ou déploiement dans ce lot.


## 11. Addendum — interface des transferts (14/12/2026)

La section 9 ci-dessus est partiellement dépassée par l'implémentation frontend suivante :

- ajout du chargement de l'historique des inscriptions par élève via `GET /enrollments/students/{student_id}`;
- affichage de l'année, de la classe, du statut, des dates et du motif;
- formulaire de transfert interne ou externe depuis l'inscription ACTIVE;
- transfert interne : sélection de la classe cible et chargement des options/filières réellement associées à cette classe; conservation de l'option source possible si elle reste compatible;
- transfert externe : saisie obligatoire de l'établissement destinataire;
- date effective et motif facultatifs;
- après transfert, rechargement de l'historique et des affectations opérationnelles;
- protection contre les réponses réseau tardives lors du changement d'élève;
- messages de conflit HTTP 409 présentés à l'utilisateur.

Validation frontend après cette tranche :
- 24 tests ciblés réussis sur 24 (page Inscriptions et service);
- Oxlint : 0 avertissement, 0 erreur;
- TypeScript project build : réussi;
- build Vite de production : réussi, 804 modules transformés.

### Limite métier prioritaire non résolue

Le parcours d'admission initial reste incomplet : l'API `POST /enrollments` crée encore une inscription sans créer simultanément l'affectation opérationnelle consommée par présence, facturation et pilotage. L'interface actuelle sait préparer/activer séparément une affectation, mais ces deux opérations ne constituent pas une admission atomique. Il ne faut pas contourner ce problème par deux appels frontend non transactionnels.

Prochaine tranche P0 recommandée : concevoir une commande d'admission atomique qui valide élève, année, classe, option et auteur, puis crée l'inscription et l'affectation opérationnelle dans une seule transaction SQLite; ajouter le formulaire frontend correspondant et des tests de rollback, doublon et isolation tenant. Les données historiques divergentes restent hors périmètre de toute correction automatique.

## 12. Admission initiale atomique (15/12/2026)

Le parcours d'admission initial a été complété sans créer de troisième modèle métier et sans migration de schéma.

### Contrat applicatif et API

- POST /enrollments exige désormais un auteur authentifié (ADMIN ou DIRECTION via le garde RBAC existant).
- L'année scolaire doit être ACTIVE; une année DRAFT ou CLOSED ne peut pas recevoir une admission opérationnelle.
- L'élève doit appartenir au tenant et être actif; la classe doit appartenir au tenant et être active.
- L'option est facultative. Lorsqu'elle est fournie, elle doit appartenir au tenant, être active et disposer d'une association active avec la classe choisie.
- L'inscription administrative ACTIVE et l'affectation opérationnelle ACTIVE sont créées par une seule commande.
- Le dépôt SQLite utilise BEGIN IMMEDIATE, vérifie les conflits actifs, puis insère les deux enregistrements avant le commit. Toute erreur annule les deux insertions.
- Les index uniques existants restent les derniers garde-fous contre les admissions concurrentes. Aucun changement de migration ou de schéma n'a été nécessaire.
- Les conflits d'admission/d'affectation sont traduits en HTTP 409; les références tenant-scoped absentes renvoient 404; les sélections métier invalides renvoient 400.
- Si un historique existant contient déjà une inscription active sans affectation, ou une affectation active sans inscription, le système refuse la nouvelle admission (409) sans tenter de réconciliation automatique.

### Interface

- Ajout du formulaire Admission / réinscription dans /app/enrollments.
- Sélection de l'élève, de l'année active, de la classe active et de l'option/filière effectivement active pour cette classe.
- Saisie facultative de la date, de l'établissement précédent, de la classe précédente et du motif/provenance.
- Un seul appel API est envoyé pour l'admission; les historiques d'inscription et d'affectation sont ensuite rechargés.
- Le formulaire bloque les doubles soumissions et désactive l'admission lorsqu'aucune année active n'est disponible.

### Tests et contrôles

- Tests de dépôt SQLite : admission cohérente, conflit de doublon et rollback lorsqu'une erreur survient à l'insertion de l'affectation.
- Tests HTTP : admission crée automatiquement l'affectation active; doublon 409; élève et classe d'un autre tenant refusés; association option/classe inactive refusée sans insertion partielle; transferts interne et externe préservés.
- Validation backend ciblée au 15/12/2026 : **30 tests réussis sur quatre modules d'intégration**, Ruff sans erreur, Mypy sans erreur sur les trois modules applicatifs/API contrôlés.
- Validation frontend : **233 tests réussis sur 49 fichiers**, Oxlint 0 avertissement / 0 erreur, TypeScript réussi, build Vite production réussi (804 modules transformés).
- git diff --check réussi; les avertissements affichés concernent uniquement les conversions de fins de ligne CRLF annoncées par Git.
- La suite backend complète a dépassé la fenêtre d'exécution de 120 secondes du runner et n'est pas déclarée validée. Les tests ciblés ci-dessus constituent la preuve de validation de ce lot.

Aucune base existante n'a été modifiée, aucune migration n'a été appliquée, aucun commit/push/déploiement n'a été effectué.
