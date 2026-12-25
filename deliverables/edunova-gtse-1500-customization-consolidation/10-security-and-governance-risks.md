# Risques sécurité et gouvernance

Ce registre distingue défaut prouvé, risque de conception et point non testé. Aucun exploit ni incident n'a été exécuté/reproduit.

| ID | Risque / preuve | Niveau proposé | Décision ou mesure requise |
|---|---|---|---|
| RSK-01 | Définition custom sans version de schéma dans migration 085 | Élevé avant multi-release | EX-03 + ARCH-01; préserver les enregistrements et dry-run |
| RSK-02 | ADMIN et DIRECTION partagent les endpoints custom; pas d'ACL champ/record identifiée dans routes/custom_modules.py | Élevé si données sensibles | GOV-01, classer santé/RH/mineurs; limiter modules/records selon politique |
| RSK-03 | AcademicPolicyProfile versionnée mais lien complet à chaque calcul non confirmé | Élevé académique | EX-01, oracle historique et trace de version |
| RSK-04 | Fee-type version/snapshots existent mais approbation/preview end-to-end non prouvées | Élevé finance | EX-02; pas de nouvel auto-publish avant preuve |
| RSK-05 | Pas de preview de policy/frais identifiée | Élevé sur nouvelle publication | ARCH-02, read-only, source version et résultat reproductible |
| RSK-06 | Pas de preuve de restauration générale; audit profil seul | Élevé continuité | GOV-02, sauvegarde indépendante, restaurer version sans écraser effet |
| RSK-07 | Updates custom sans version attendue observée | Moyen/élevé concurrence | GOV-03, conflits explicites et test deux admins |
| RSK-08 | Délégation a une durée bornée au repo, sémantique d'action concurrente à prouver | Moyen/élevé auth | course revoke/publish, vérifier chaque commande serveur |
| RSK-09 | Champs libres peuvent héberger plus de données sensibles qu'attendu | Élevé privacy | classer, minimiser, prévenir, ACL et rétention |
| RSK-10 | Propositions IA peuvent impliquer traitement externe si consentement/conditions le permettent | Élevé confidentialité | limiter prompt à structure, ne pas envoyer valeurs, vérifier policy/consentement |
| RSK-11 | Logo URL non-data URI longueur <=500; fetch/usage externe non établi | À étudier, pas fail démontré | vérifier rendu, CSP/SSRF uniquement si le serveur charge l'URL |
| RSK-12 | Score officiel incorrect (105 annoncé 100; table complémentaire incohérente) | Certain, documentaire | DOC-01 et validation produit avant tout score |
| RSK-13 | Aucun parcours de compatibilité config release démontré | Élevé après extensions | ARCH-01, check avant rollout, blocage clair |
| RSK-14 | Qualité UX/accessibilité non observée | Produit | UX-01/02 et UAT par rôle/device |

## Cloisonner les privilèges

Séparer capabilities : view, edit draft, submit review, approve, publish, archive, export, restore. Le serveur décide chaque action avec tenant et permission actuels; l'interface ne constitue pas un contrôle. Les décisions D1/D2 et le RACI restent des prérequis.

## Données personnelles

Un module annexe doit expliquer sa finalité et éviter santé/famille/notes intimes, surtout mineurs, tant que la classification, base juridique, audience, export et durée n'ont pas de validation. Le journal d'audit garde l'identité et le diff minimisé; pas les contenus complets sensibles.

## Barrière de mise en production

Les niveaux P0 du backlog bloquent l'ouverture d'une nouvelle publication/self-service à fort impact, pas l'usage entier de l'ERP sur la seule base d'une hypothèse. Tout défaut concret découvert en test futur doit suivre réponse incident séparée.
