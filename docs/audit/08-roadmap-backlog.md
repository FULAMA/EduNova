# Phase 8 — Roadmap de remédiation et backlog priorisé

Date : 2026-12-14.
Estimations indicatives en jours-personne (j.p.), à recalibrer après découpage technique. Les tickets ne constituent pas une autorisation de modifier le code dans le cadre de cet audit.

## Lot 0 — Bloquants avant pilote

| ID | Priorité | Ticket | Critère d'acceptation | Estimation |
|---|---|---|---|---:|
| EDN-AUD-001 | P0 | Utiliser le rôle du membership pour filtrer les annonces publiées | Test HTTP où rôle global ≠ rôle tenant ; aucune audience non autorisée n'est retournée | 1 |
| EDN-AUD-002 | P0 | Corriger les scripts de démarrage avec chemin E:/F: codé en dur | Scripts utilisent `$PSScriptRoot` ; test depuis autre répertoire ; aucun chemin F: résiduel | 0.5 |
| EDN-AUD-003 | P0 | Exécuter pip-audit sur environnement reconstruit | Rapport sans vulnérabilité exploitable ou exceptions approuvées et datées | 1 |
| EDN-AUD-004 | P0 | Vérifier export, backup et restauration tenant | Restauration testée sur base isolée ; contrôles intégrité et comptage réussis | 2 |
| EDN-AUD-005 | P0 | Établir la configuration de déploiement pilote | Variables/secrets, TLS, CORS, logs, processus, migrations et rollback documentés | 2 |
| EDN-AUD-006 | P0 | Ajouter test de non-divulgation multi-tenant sur toutes les routes sensibles | Matrice automatisée tenant A/B pour élèves, notes, bulletins, frais, annonces, fichiers | 2 |

## Lot 1 — Parcours scolaires cœur

| ID | Priorité | Ticket | Critère d'acceptation | Estimation |
|---|---|---|---|---:|
| EDN-AUD-007 | P1 | Étendre import élèves à un dossier scolaire complet | Mapping CSV/XLSX, date naissance, responsables, contacts, classe, validation et rapport d'erreur | 4 |
| EDN-AUD-008 | P1 | Ajouter import de masse idempotent et reprise | Import interrompu reprenable sans doublons ; rapport de résultat exportable | 3 |
| EDN-AUD-009 | P1 | Unifier inscription et affectation annuelle dans les parcours UI | L'utilisateur distingue admission, réinscription, affectation et transfert | 2 |
| EDN-AUD-010 | P1 | Ajouter transferts internes et externes dans UI | Historique, motif, date, destination, classe cible et règles de cohérence | 3 |
| EDN-AUD-011 | P1 | Ajouter saisie collective des présences | Feuille classe, statut en masse, justification, validation et historique versionné | 3 |
| EDN-AUD-012 | P1 | Ajouter saisie de notes par enseignant | Affectations filtrées, verrouillage période, validation et correction auditée | 5 |
| EDN-AUD-013 | P1 | Compléter le portail enseignant | Classes, matières, notes, présences, devoirs et calendrier disponibles par rôle | 5 |
| EDN-AUD-014 | P1 | Compléter le portail parent 360° | Bulletins, résultats, présence, solde, annonces et sélection multi-enfants | 3 |
| EDN-AUD-015 | P1 | Construire le moteur d'emploi du temps | Contraintes classe/enseignant/salle, conflits, calendrier et vue mobile | 6 |
| EDN-AUD-016 | P1 | Paramétrer les bulletins et barèmes RDC | Maxima, pondérations, options, cycles et modèles versionnés validés par écoles pilotes | 5 |
| EDN-AUD-017 | P1 | Générer les bulletins et palmarès en masse | Lot de 500+ élèves, reprise, suivi d'état, PDF vérifiés et audit | 3 |
| EDN-AUD-018 | P1 | Ajouter les workflows de discipline et conduite | Incidents, sanctions, observations et consultation autorisée parent | 4 |

## Lot 2 — Finance et communications

| ID | Priorité | Ticket | Critère d'acceptation | Estimation |
|---|---|---|---|---:|
| EDN-AUD-019 | P1 | Ajouter ouverture/fermeture et clôture de caisse | Fond initial, mouvements, comptage, écarts, validation et audit | 4 |
| EDN-AUD-020 | P1 | Ajouter dépenses et comptabilité de base | Catégories, pièces, approbations, rapports et export | 5 |
| EDN-AUD-021 | P1 | Ajouter rapprochement Mobile Money | Webhooks signés, idempotence, statut asynchrone, rapprochement et litiges | 5 |
| EDN-AUD-022 | P1 | Mettre en place un service de livraison des annonces | Email/SMS/push, consentement, retries, statuts et journaux | 4 |
| EDN-AUD-023 | P1 | Ajouter les préférences de communication par utilisateur | Opt-in/out, canaux, préférences parent et journal de consentement | 2 |
| EDN-AUD-024 | P1 | Automatiser alertes d'absence et d'impayés | Règles configurables, anti-spam, historique et désactivation par école | 3 |

## Lot 3 — SaaS, architecture et résilience

| ID | Priorité | Ticket | Critère d'acceptation | Estimation |
|---|---|---|---|---:|
| EDN-AUD-025 | P1 | Construire le module Platform plans/abonnements | Essai, plans, renouvellement, suspension, réactivation, facturation et audit opérateur | 7 |
| EDN-AUD-026 | P1 | Ajouter quotas et feature flags par tenant | Limites élèves/utilisateurs/stockage, alertes, upgrade/downgrade | 4 |
| EDN-AUD-027 | P1 | Ajouter rate limiting partagé | Plusieurs workers partagent la même fenêtre ; tests concurrence et fail-open/fail-closed documentés | 3 |
| EDN-AUD-028 | P1 | Mesurer SQLite et décider du passage PostgreSQL | Test charge multi-tenant ; seuils documentés ; plan migration réversible | 4 |
| EDN-AUD-029 | P1 | Mettre en place outbox/inbox pour intégrations | Publication transactionnelle, retries bornés, déduplication et dead-letter | 5 |
| EDN-AUD-030 | P1 | Ajouter campus/branch comme dimension métier | Isolation et consolidation multi-campus, rôles, rapports et migrations | 5 |
| EDN-AUD-031 | P2 | Ajouter internationalisation complète | Français, anglais et langues locales gérées par dictionnaires ; tests de fallback | 4 |
| EDN-AUD-032 | P2 | Ajouter modèle pays/réglementation | Packs pays versionnés pour calendriers, cycles, bulletins, examens et devises | 6 |
| EDN-AUD-033 | P2 | Finaliser offline-first mobile | Journal de sync, conflits, chiffrement local, tests coupure réseau et reprise | 8 |
| EDN-AUD-034 | P2 | Ajouter observabilité et support opérationnel | Logs structurés, métriques, traces, alertes, corrélation tenant et tableau de santé | 4 |
| EDN-AUD-035 | P2 | Ajouter tests accessibilité et responsive | WCAG ciblé, clavier, lecteur d'écran, mobile 360 px, réseau lent | 3 |
| EDN-AUD-036 | P2 | Automatiser la cohérence RBAC frontend/backend | Matrice générée ou tests contractuels ; aucun écran proposé si API renvoie 403 | 2 |
| EDN-AUD-037 | P2 | Renforcer la couverture de typage | MyPy avec `--check-untyped-defs` progressivement activé ; dette documentée | 3 |

## Ordre de livraison conseillé

1. Lot 0 : fermer les risques sécurité et exploitation avant pilote.
2. Lot 1 : terminer les opérations quotidiennes de secrétariat, enseignant, parent et direction.
3. Lot 2 : sécuriser la trésorerie et rendre les communications réellement livrables.
4. Lot 3 : industrialiser l'abonnement SaaS, la montée en charge et la résilience.
5. Modules RH, bibliothèque, transport, cantine et santé : seulement après entretiens clients et validation de la disposition à payer.

## Definition of Done transversale

- Tests unitaires, intégration HTTP, autorisation négative et multi-tenant.
- Migration testée sur base vide et snapshot réaliste.
- Journal d'audit et idempotence pour écriture financière/scolaire sensible.
- Documentation utilisateur par rôle et erreurs actionnables.
- Accessibilité, responsive et réseau faible vérifiés.
- Métriques minimales, support et rollback documentés.
