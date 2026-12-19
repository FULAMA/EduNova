# Lot 14 — Passerelle IA multi-fournisseurs et confidentialité

Date : 15 décembre 2026
Branche : `dev/edunova-completion-2026-12-14`

## Constat initial

L'IA produit était principalement implémentée dans `EduNovaAIPedagogicalService` autour de Gemini, avec un repli heuristique hors ligne. Le projet contenait aussi des agents internes d'ingénierie, qui ne constituent pas encore un copilote métier destiné aux écoles.

## Réalisations

- Ajout de `OpenAICompatibleChatClient`, une passerelle commune compatible avec Groq, OpenRouter, Qwen et Mistral.
- Ajout d'une sélection de fournisseur via `EDUNOVA_AI_PROVIDER` : `gemini`, `groq`, `openrouter`, `qwen`, `mistral` ou `auto`.
- Mode `auto` : essaie uniquement les fournisseurs dont une clé est configurée, dans l'ordre Groq, OpenRouter, Qwen, Mistral.
- Modèles configurables par variables d'environnement, avec valeurs par défaut :
  - Groq : `openai/gpt-oss-20b`
  - OpenRouter : `openai/gpt-oss-20b:free`
  - Qwen : `qwen-plus`
  - Mistral : `mistral-small-latest`
  - Gemini : `gemini-1.5-flash` (surcharge possible)
- Adaptation du service pédagogique existant : les trois fonctionnalités actuelles utilisent désormais la passerelle commune et conservent le moteur heuristique en cas d'indisponibilité.
- Hôtes HTTPS et chemins API fixés dans le code : aucune URL arbitraire fournie par l'utilisateur, réduisant le risque SSRF.
- Timeout réseau de 12 secondes, réponse limitée à 1 Mo, format JSON imposé et validation du contenu.
- Les secrets ne sont jamais renvoyés dans les réponses ni écrits dans les journaux.

## Configuration

Le fournisseur est sélectionné avec `EDUNOVA_AI_PROVIDER`.

Clés reconnues :
- `GROQ_API_KEY`
- `OPENROUTER_API_KEY`
- `DASHSCOPE_API_KEY`
- `MISTRAL_API_KEY`
- `GEMINI_API_KEY`

Surcharges de modèles :
- `EDUNOVA_GROQ_MODEL`
- `EDUNOVA_OPENROUTER_MODEL`
- `EDUNOVA_QWEN_MODEL`
- `EDUNOVA_MISTRAL_MODEL`
- `EDUNOVA_GEMINI_MODEL`

Aucune clé n'a été générée, demandée, affichée ou persistée par ce lot. Sans clé, le mode hors ligne demeure opérationnel.

## Confidentialité par défaut

Les fonctions pédagogiques traitent des données scolaires. L'envoi vers un fournisseur externe est donc désactivé par défaut, même lorsqu'une clé API existe.

- `EDUNOVA_AI_ALLOW_STUDENT_DATA=false` par défaut.
- L'établissement doit définir explicitement `EDUNOVA_AI_ALLOW_STUDENT_DATA=true` après validation de sa politique de confidentialité, des conditions du fournisseur, de la base légale et des transferts éventuels.
- Sans cet accord explicite, les moteurs heuristiques locaux sont utilisés.
- Cette mesure ne remplace pas une politique complète de minimisation, de conservation, de résidence des données et de gestion des sous-traitants.

## Tests

- Tests passerelle : couverture des quatre fournisseurs, hôtes, configuration, absence de clé, réponse invalide et opt-in.
- Tests HTTP pédagogiques : accès, règles parent/élève et génération hors ligne.
- Résultat ciblé : **17 tests réussis**.
- Aucune migration de base de données.
- Aucun changement du contrat HTTP existant.

## Limites

- La passerelle est intégrée au service pédagogique existant ; le copilote IA transversal (direction, secrétariat, finances, RH) n'est pas encore livré.
- Les clés API et accords de traitement de données restent à fournir par l'établissement.
- Aucun fournisseur externe n'a été appelé durant les tests.
- Le mode `auto` gère un repli séquentiel simple, sans circuit breaker ni quotas par établissement.
- L'IA ne doit pas décider seule des admissions, sanctions, délibérations, paiements ou décisions RH.

## État de livraison

- Pas de migration.
- Pas de commit, push ou déploiement.
- Les bases persistantes sont préservées.
- Les modifications préexistantes du working tree restent intactes.
