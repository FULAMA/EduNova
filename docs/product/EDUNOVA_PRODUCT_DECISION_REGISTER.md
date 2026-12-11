# EduNova — Registre des décisions produit et métier V1

**Version :** 1.0 — registre de travail  
**Date :** 8 décembre 2026  
**Branche de référence :** `docs/functional-requirements-v1`  
**Statut :** propositions non ratifiées ; aucune règle de production ne change par ce document.

## 1. Règles de gouvernance

Chaque décision doit avoir un identifiant, un responsable métier, les options considérées, les impacts, une preuve attendue et un statut. Les recommandations ci-dessous servent à cadrer les ateliers ; elles ne valent pas validation.

Statuts : **À instruire**, **Proposée**, **Validée**, **Rejetée**, **À réexaminer**.

Aucune décision touchant les permissions, la conservation de données, les paiements, les résultats scolaires ou les données de mineurs ne doit être implémentée sans validation explicite et tests de sécurité associés.

## 2. Décisions à instruire

| ID | Sujet | Proposition de départ | Décideur à impliquer | Preuve nécessaire |
|---|---|---|---|---|
| DEC-01 | Identifiant élève | Identifiant interne immuable, distinct du matricule affiché ; unicité du matricule au niveau de l’établissement à confirmer | Direction + secrétariat | Échantillons anonymisés de registres de 2 écoles |
| DEC-02 | Dossier minimal | Ne collecter que les champs indispensables au fonctionnement et aux obligations de l’école ; rendre e-mail/téléphone facultatifs sauf justification | Direction + responsable données | Cartographie des usages réels de chaque champ |
| DEC-03 | Réinscription | Réutiliser le dossier élève existant ; créer une nouvelle inscription par année scolaire | Direction + secrétariat | Cas réels anonymisés de réinscription |
| DEC-04 | Transfert | Préserver l’historique, clôturer l’affectation précédente et tracer la date/motif ; ne jamais effacer les résultats ou reçus | Direction | Processus actuel de transfert |
| DEC-05 | Promotion / redoublement | Prévisualisation individuelle et en lot, confirmation humaine ; pas de promotion automatique sans règle validée | Direction + conseil pédagogique | Règlement scolaire et cas limites |
| DEC-06 | Présence | Pointage par roster, statuts configurables limités (présent, absent, retard) et correction historisée | Direction + enseignants | Observation d’un appel réel sans données personnelles |
| DEC-07 | Droits enseignants | Accès limité aux classes/matières affectées ; distinguer consulter, saisir, soumettre et corriger ; aucun accès global. Décider explicitement des endpoints IA (feedback bulletin, diagnostic de risque) et des contestations de notes : accès réservé ADMIN/DIRECTION par défaut, ou accès enseignant limité par affectation active, année, classe et matière | Direction + responsables pédagogiques + sécurité | Matrice par route et tests d’autorisation négatifs, incluant enseignant non affecté, affectation inactive, autre classe et autre tenant |
| DEC-08 | Notes et bulletins | Barèmes, coefficients, arrondis, périodes et publication configurables par cycle/niveau ; verrouillage après publication avec procédure de correction auditée | Direction + responsables pédagogiques | Grilles de cotation et bulletins anonymisés |
| DEC-09 | Paiements | Paiements partiels autorisés si la politique de l’école le prévoit ; devise explicite par opération ; correction par contre-écriture, jamais par effacement silencieux | Comptable + direction | Procédures caisse et reçus anonymisés |
| DEC-10 | USD/CDF | Conserver la devise et le montant d’origine ; si conversion nécessaire, enregistrer taux, source et date sans réécrire l’opération initiale | Comptable + direction | Méthodes de calcul réellement utilisées |
| DEC-11 | Mode hors ligne | Commencer par lecture/cache et brouillons locaux ; aucune synchronisation silencieuse ; idempotence, résolution de conflits et indicateur de statut obligatoires | Direction + utilisateurs + sécurité | Tests de coupure réseau sur appareils cibles |
| DEC-12 | Offre commerciale | Tester une tarification par établissement avec frais d’installation/formation distincts ; ne pas fixer de prix final avant mesure du coût de support et entretiens d’achat | Direction d’école + responsable produit | 5 entretiens d’achat minimum et coût de service estimé |

## 3. Décisions transversales complémentaires

| ID | Sujet | Garde-fou proposé | Validation requise |
|---|---|---|---|
| DEC-13 | Multi-établissement | Toute requête est scellée au tenant actif côté serveur ; tests cross-tenant sur chaque domaine | Revue sécurité |
| DEC-14 | Comptes parent | Association enfant-parent vérifiée par un processus contrôlé ; aucune association fondée uniquement sur le nom | Direction + responsable données |
| DEC-15 | Conservation / suppression | Politique par catégorie de données, finalité, obligation et durée ; procédure de demande et de traçabilité | Revue juridique locale |
| DEC-16 | Sauvegarde | Sauvegardes chiffrées, accès restreint, restauration testée et journalisée | Responsable technique |
| DEC-17 | Notifications | Aucun détail sensible sur écran verrouillé ; préférences de canal et contrôle de destinataire | Direction + représentants parents |
| DEC-18 | Support et formation | Formation par rôle, documentation simple, procédure de support et temps de réponse annoncé | Direction + équipe produit |

## 4. Critères de ratification

Une décision est ratifiable lorsque :
1. le problème métier et le rôle concerné sont documentés ;
2. les options et conséquences sont comprises ;
3. les cas limites sont couverts ;
4. les impacts sur les données, permissions, sécurité et conformité sont examinés ;
5. le décideur compétent est identifié ;
6. les critères d'acceptation sont mesurables ;
7. les tests de non-régression sont prévus.

## 5. Ordre recommandé des ateliers

1. **Atelier secrétariat (45–60 min)** : DEC-01 à DEC-05.
2. **Atelier pédagogique (60 min)** : DEC-06 à DEC-08.
3. **Atelier finance (45–60 min)** : DEC-09 et DEC-10.
4. **Atelier direction / sécurité (60 min)** : DEC-07 et DEC-13 à DEC-18.
5. **Atelier pilote / commercial (45 min)** : DEC-11 et DEC-12.

L'ordre peut être adapté aux disponibilités des établissements. Les ateliers doivent utiliser des données fictives ou anonymisées.

## 6. Registre de validation

Aucune décision n'est validée à la création de ce document.

| ID | Statut | Validé par | Date | Référence de preuve |
|---|---|---|---|---|
| DEC-01 à DEC-18 | À instruire | — | — | — |

## 7. Conditions avant développement

- Ne pas modifier le RBAC avant ratification de DEC-07 et revue sécurité.
- Ne pas ouvrir les endpoints IA ou les contestations aux enseignants sans preuve d'affectation active et tests négatifs ; les comportements actuellement permissifs ne constituent pas une validation métier.
- Ne pas développer les calculs définitifs de notes avant ratification de DEC-08.
- Ne pas modifier le modèle de paiement avant ratification de DEC-09 et DEC-10.
- Ne pas importer de données réelles d'élèves avant revue de confidentialité, droits d'accès, sauvegarde/restauration et accord de l'établissement.
- Ne pas annoncer une capacité hors ligne avant tests de synchronisation et de reprise.
- Ne pas publier une grille tarifaire définitive avant entretiens et calcul du coût complet de service.
