# EduNova Intelligence Platform — architecture baseline

## Décision

La plateforme Intelligence est un bounded context indépendant. Elle n'accède jamais directement à la base scolaire. Elle communique avec les capacités métier via des API HTTP versionnées et des événements publiés.

## Composants

- Conversation Gateway : cycle de vie, contexte borné et transport streaming.
- Model Gateway : sélection de fournisseur, quotas, délais, reprises et politique de résidence des données.
- Voice Gateway : adaptateurs speech-to-text et text-to-speech. La voix est un canal, jamais une preuve d'identité ou d'autorisation.
- Agent Runtime : planification, sélection d'outils et état d'exécution.
- Tool Registry : liste blanche explicite avec permission et confirmation requises.
- Memory Service : mémoire cloisonnée par tenant, finalité, provenance, durée de conservation et suppression.
- Policy Engine : acteur, tenant UID actif, permission, classification, finalité et validation humaine.
- Audit/Observability : correlation IDs, télémétrie expurgée et résultats d'action.

## Frontières de confiance

1. L'API authentifie l'utilisateur et résout le tenant depuis le JWT validé et l'adhésion active. Un tenant transmis par le client n'est jamais autoritaire.
2. Chaque invocation d'outil transporte le contexte acteur/tenant dérivé côté serveur. Le service métier revalide l'autorisation ; le contrôle de la plateforme ne le remplace pas.
3. Aucun accès base de données, SQL, ORM ou repository métier n'est autorisé dans ce package.
4. Les modèles externes ne reçoivent que le minimum nécessaire. Les données confidentielles exigent un opt-in explicite du tenant ; les données restreintes sont bloquées.
5. Toute mutation exige une confirmation explicite, une clé d'idempotence et une trace d'audit. Les opérations sensibles conservent leurs workflows de validation métier.
6. La sortie du modèle est une entrée non fiable : elle ne définit ni permissions, ni tenant, ni schéma d'outil, ni URL, ni code exécutable.

## Contrats et versionnement

- API : `/api/v1/intelligence/...`, schémas OpenAPI.
- Événements : `edunova.intelligence.<event>.v1`, avec event ID, tenant UID, acteur, correlation ID, date et version du schéma.
- Les consommateurs sont idempotents ; les reprises ne doivent pas dupliquer les effets métier.
- Toute rupture de contrat implique une nouvelle version majeure.

## Incréments livrés

### Fondation
Contrats de domaine typés, moteur de politique fail-closed, registre explicite d'outils, orchestrateur contrôlé par politique et ports d'intégration. Aucun adaptateur de modèle externe n'est encore raccordé.

### Conversation Gateway — première tranche
- API versionnée : création, liste et lecture des conversations ; ajout de messages utilisateur.
- Authentification par access JWT et vérification de l'adhésion active au tenant.
- Permission dédiée `intelligence.conversation.use`, évaluée côté serveur à chaque requête.
- Cloisonnement simultané par tenant UID et utilisateur propriétaire.
- Migration dédiée, index de recherche, limite de taille des titres/messages et pagination bornée.
- Clé `Idempotency-Key` pour neutraliser les renvois de messages identiques.
- Suppression propriétaire des conversations avec cascade sur les messages ; l'événement d'audit de suppression est conservé.
- Limitation des créations (10/minute) et des messages (20/minute) par acteur/tenant ; l'implémentation actuelle est locale au processus et devra être remplacée par un limiteur partagé en déploiement multi-worker.
- Classification `confidential` par défaut ; aucun prompt n'est transmis à un fournisseur IA à ce stade.
- Journal d'audit des créations, lectures, listes, ajouts, rejouements idempotents et suppressions.

**Limite fonctionnelle actuelle :** les messages sont persistés, mais aucune réponse IA n'est générée. Le Model Gateway n'est pas encore connecté. La politique de rétention et les outils métier read-only restent à livrer.

## Étapes suivantes

1. Terminer les contrôles de rétention, suppression et limitation de débit du Conversation Gateway.
2. Outils métier en lecture seule via les services/API existants, avec permissions et provenance.
3. Model Gateway : fournisseurs interchangeables, opt-in tenant pour les données confidentielles, quotas et circuit breaker.
4. Voice Gateway : transcription et synthèse, sans utiliser la voix comme preuve d'identité.
5. Memory Service : mémoire tenant-scoped, provenance, durée de conservation et suppression.
6. Agent Runtime : orchestration limitée par les politiques et le registre d'outils.


## Extension livrée — outils métier en lecture seule, modèle et voix

### Outils métier en lecture seule
- Catalogue explicite : `school.overview.read` et `school.finance.summary.read`.
- Autorisations vérifiées à l'exécution, en plus du filtrage du catalogue.
- Tenant UID et utilisateur issus exclusivement du contexte authentifié côté serveur ; aucun identifiant de tenant accepté dans les arguments.
- Exécution via le cas d'utilisation applicatif `GetDirectionDashboard`, jamais par requête SQL depuis la plateforme Intelligence.
- Sorties agrégées et minimisées, avec source, horodatage, tenant UID et correlation ID.
- Aucun outil de mutation enregistré. Les arguments client sont rejetés.

### Model Gateway — fondation
- Adaptateur indépendant du fournisseur, réutilisant le client compatible OpenAI déjà présent (Groq, OpenRouter, Qwen, Mistral).
- Contexte borné (40 messages maximum, 20 transmis, 8 000 caractères par message).
- Sortie structurée validée ; aucune réponse vide ou non conforme n'est acceptée.
- Données confidentielles bloquées par défaut. Un consentement explicite de l'établissement est requis ; les données restreintes restent interdites même avec consentement.
- Le Gateway n'est pas encore raccordé au flux de conversation : la configuration de consentement par établissement et le traitement de la réponse doivent être livrés avant activation. Aucune clé API ni aucun fournisseur externe n'a été sollicité.

### Voice Gateway — première capacité navigateur
- Dictée française via Web Speech API lorsque le navigateur la prend en charge.
- L'utilisateur démarre et arrête explicitement le microphone.
- La transcription est insérée dans le brouillon et n'est envoyée qu'après action explicite sur « Envoyer ».
- Aucun enregistrement audio n'est envoyé au backend par cette première version.
- La synthèse vocale des réponses et les commandes vocales métier restent à intégrer après le raccordement sécurisé du Model Gateway.

### Vérifications
- Tests ciblés backend : 27 réussis.
- Tests du composant Intelligence : 2 réussis.
- Lint frontend : 0 erreur, 1 avertissement préexistant dans PlatformControlPage.
- Build frontend : réussi.
- Aucun appel à un fournisseur IA externe, aucune migration et aucune mutation de données métier.


## Raccordement conversationnel sécurisé — migration 083

### Traitement du message
- Le message utilisateur est persisté avant traitement.
- Les conversations sont relues exclusivement dans le périmètre tenant UID + propriétaire.
- Une intention simple est routée vers un outil métier en lecture seule, selon une liste fermée de déclencheurs.
- L'outil est exécuté avec le contexte authentifié et ses permissions ; son résultat et sa provenance sont ajoutés au contexte IA.
- Le Model Gateway produit une réponse structurée qui est persistée comme message assistant.
- En cas d'absence de fournisseur ou d'erreur, le message utilisateur reste conservé et l'interface expose un état explicite.

### Consentement externe par établissement
- Migration 083 : table `intelligence_tenant_settings`, consentement désactivé par défaut.
- Seul le rôle ADMIN reçoit `intelligence.ai.consent.manage`.
- Routes :
  - `GET /api/v1/intelligence/settings/external-ai-consent`
  - `PUT /api/v1/intelligence/settings/external-ai-consent`
- Chaque modification du consentement est auditée et rattachée au tenant et à l'acteur.
- L'interface expose l'état et l'action d'autorisation uniquement aux administrateurs.

### Classification des données
- Les messages ordinaires sont classifiés confidentiels.
- Détection conservatrice de certains marqueurs sensibles (identifiants, secrets, données médicales) et classement en restreint.
- Si une conversation contient une donnée restreinte, aucun contenu de cette conversation n'est envoyé à un fournisseur externe, même après consentement.
- Le consentement du tenant ne déverrouille jamais la classe restreinte.

### Voix
- La dictée vocale remplit le brouillon, puis l'utilisateur confirme l'envoi.
- Les réponses assistant disposent d'une action « Lire à voix haute » via la synthèse vocale du navigateur.
- La lecture audio n'est pas automatique.

### Limites restantes avant production
- La classification sensible actuelle est une détection heuristique ; elle doit être renforcée par un moteur DLP et des tests adversariaux.
- La sélection d'outils est déterministe et limitée aux indicateurs scolaires et financiers disponibles ; RH, secrétariat, présences et recherche conversationnelle suivront.
- Les clés fournisseurs ne doivent être configurées qu'après validation de la politique de résidence, rétention et traitement des données.
- Aucun fournisseur externe n'a été appelé durant les tests.



## Extension des outils métier — RH et secrétariat (18 décembre 2026)

- `school.hr.summary.read`: compteurs du personnel par statut, demandes de congés par statut et invitations par statut.
- `school.secretariat.queue.read`: volumes de dossiers par statut, dossiers échus et demandes non encore affectées.
- Chaque source agrège côté repository et filtre obligatoirement par `tenant_uid` ; aucun nom, e-mail, motif de congé, note de dossier ou identifiant personnel n'est exposé à l'outil.
- Les outils ne sont visibles et exécutables qu'avec les permissions `hr.directory.read` et `secretariat.queue.read` respectivement.
- Le routage conversationnel utilise des déclencheurs déterministes et une allowlist. Les arguments fournis par le client sont refusés.
- Les résultats incluent la source, le tenant, l'horodatage et le correlation ID ; les événements d'utilisation restent auditables.
- La couverture des présences n'est pas encore activée : elle exige un cas d'utilisation agrégé dédié, plutôt que l'agrégation ad hoc de dossiers individuels.


## Présences et signaux de vigilance — 18 décembre 2026

- `school.attendance.summary.read` expose des compteurs globaux et sur 30 jours : présents, absents, retards, absences justifiées/non justifiées et taux de présence. Aucun identifiant d'élève n'est retourné.
- La source est `SQLiteAttendanceRepository.intelligence_summary`, filtrée par `tenant_id` dès la requête SQL.
- `school.direction.alerts.read` consolide les agrégats RH, secrétariat, présence et finance pour produire des signaux explicables.
- Le signal de présence faible n'est émis que si au moins 20 relevés sont disponibles sur la fenêtre de 30 jours et que le taux est inférieur à 90 %, afin de limiter les alertes sur petits échantillons.
- Les seuils sont provisoires et doivent devenir configurables par établissement avant production.
- Les signaux sont informatifs : aucune notification, sanction, mutation ou action métier n'est déclenchée automatiquement.
- L'accès est protégé par `direction.dashboard.read`, permission déjà réservée à ADMIN/DIRECTION dans les rôles par défaut. Les accès délégués restent vérifiés par le moteur de permissions.


## Séparation consentement externe / outils internes — 18 décembre 2026

- Les outils métier en lecture seule sont exécutés localement après validation de l'acteur, de ses permissions et du tenant.
- Leur exécution ne dépend plus du consentement au fournisseur IA externe.
- Si le consentement est désactivé et qu'une requête correspond à un outil autorisé, EduNova produit une réponse déterministe depuis l'agrégat métier, la persiste comme réponse assistant et indique explicitement qu'aucun fournisseur externe n'a été contacté.
- Si la requête ne correspond à aucun outil interne, le traitement génératif reste bloqué tant que l'administrateur n'a pas donné son consentement.
- Les événements d'outils enregistrent aussi les refus et indisponibilités, pas seulement les exécutions réussies.
- Le frontend distingue désormais la disponibilité des outils internes de l'autorisation de traitement IA externe.


## Agent Runtime — première tranche (18 décembre 2026)

- Le moteur de planification est déterministe et local : il transforme les demandes reconnues en plans bornés, sans demander à un LLM de choisir des outils.
- L'intention « bilan complet » compose jusqu'à six lectures : effectifs, finances, RH, secrétariat, présences et alertes.
- Chaque étape passe encore par la façade métier, qui revalide les permissions de l'acteur et son tenant UID. Les refus et indisponibilités sont conservés comme résultats partiels et audités.
- La première version n'exécute aucune mutation, n'accepte aucun argument client pour les outils métier, n'exécute ni code, ni SQL, ni URL, et limite un plan à six étapes.
- Les alertes transversales respectent aussi les permissions des modules sources : un droit de lecture des alertes ne donne pas implicitement accès aux données RH, financières, du secrétariat ou de présence.
- Le plan et le statut de chaque étape sont renvoyés à l'interface. Les données métier restent des agrégats.
- Limite assumée : planification par règles lexicales, sans mémoire persistante ni planification libre par modèle. Ces fonctions viendront après la validation du noyau de sécurité.


## Mémoire personnelle contrôlée — 18 décembre 2026

- L'utilisateur doit enregistrer explicitement chaque mémoire via `POST /api/v1/intelligence/memories`. Aucune extraction automatique depuis les conversations n'est effectuée.
- Les mémoires sont isolées par `tenant_uid + actor_id`. Un utilisateur ne peut ni lire ni supprimer la mémoire d'un autre membre, même dans le même établissement.
- Limites : 30 mémoires actives par utilisateur, 1 000 caractères par entrée, clé stable unique, durée de conservation de 90 jours renouvelée lors d'une mise à jour.
- Les contenus détectés comme restreints par le classifieur actuel (secrets, éléments médicaux, identifiants sensibles) sont refusés. Le classifieur reste heuristique et ne constitue pas une garantie DLP exhaustive.
- Toutes les mémoires sont classifiées confidentielles, journalisées et ne sont pas injectées automatiquement dans les prompts ou transmises à un fournisseur externe.
- L'utilisateur peut lister, remplacer par clé ou supprimer ses propres mémoires. La suppression est auditée.
- Les endpoints sont protégés par l'authentification, le membership actif, le tenant déterminé côté serveur et la permission d'utiliser l'assistant.
- Cette tranche fournit le stockage et le contrôle utilisateur. La récupération contextuelle et l'injection sélective dans un agent feront l'objet d'une étape séparée, soumise au consentement externe et à la politique de classification.
