# Lot 6 — Import administratif des élèves

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Objectif

Réduire le travail manuel du secrétariat lors de la constitution initiale ou de la mise à jour du registre des élèves. Ce lot privilégie un flux administratif déjà supporté par le backend plutôt que la création d'une nouvelle API.

## Constat vérifié

- Le backend expose `POST /students/import/preview` et `POST /students/import/commit`.
- La prévisualisation ne réalise aucune écriture et contrôle les champs requis, les e-mails, les matricules, les doublons internes au fichier et les correspondances potentielles en base.
- L'import est limité à 2 000 lignes et les rôles ADMIN uniquement sont autorisés par l'API.
- Le commit recrée les élèves à travers le cas d'usage métier existant ; les échecs sont rapportés ligne par ligne.
- Avant ce lot, le secrétariat devait utiliser l'API manuellement : aucune interface d'import n'était raccordée.

## Réalisation

- Ajout des contrats frontend typés pour la prévisualisation et le commit.
- Ajout d'un parcours CSV dans la page Administration > Élèves.
- Contrôle du type de fichier et limite client de 2 Mo.
- Prévisualisation des lignes valides et invalides avant toute écriture.
- Affichage des erreurs et des doublons potentiels.
- Confirmation explicite obligatoire si des doublons potentiels existent.
- Seules les lignes valides de la prévisualisation sont envoyées au commit.
- Résultat d'import affichant les créations et les erreurs ligne par ligne.
- Actualisation du registre après import.
- Accès à l'interface réservé au rôle ADMIN ; l'API reste l'autorité de sécurité.

## Limites connues

- Import limité aux données d'identité actuellement supportées : prénom, nom, e-mail, téléphone, matricule.
- L'import ne crée pas automatiquement une inscription, une affectation de classe, un compte parent ou un compte élève. Ces opérations doivent rester des étapes administratives distinctes et traçables.
- Le commit backend est partiel par ligne : une erreur ne restaure pas les lignes déjà créées. L'interface présente le bilan réel et ne prétend pas à une transaction globale.
- Le format Excel (.xlsx) n'est pas encore pris en charge ; le CSV est le format d'échange de ce lot.

## Validation

- Tests ciblés StudentsPage : 8 réussis ; tests du service d'import : 2 ajoutés (10 tests service au total).
- Suite frontend : 247 tests sur 50 fichiers réussis.
- Oxlint : 0 avertissement, 0 erreur.
- TypeScript : réussi.
- Build de production Vite : réussi (810 modules transformés).

## Suite administrative

1. Édition complète du dossier élève et historique administratif.
2. Cycle de vie de l'élève visible dans l'interface (suspension, réactivation, retrait, diplomation), avec motif obligatoire lorsque prévu.
3. Registre des inscriptions, réinscriptions et transferts avec historique par année.
4. Affectations de classe en lot et contrôle des effectifs.
5. Gestion des personnels, invitations, rôles et habilitations.
6. Finance : vue globale par établissement, frais, encaissements, reçus, arriérés, rapprochement et exports.
7. Documents administratifs, archivage, attestations et communications.

## Protection des données

Aucune base de données n'a été migrée ou modifiée dans ce lot. Aucun commit, push ou déploiement n'a été effectué.
