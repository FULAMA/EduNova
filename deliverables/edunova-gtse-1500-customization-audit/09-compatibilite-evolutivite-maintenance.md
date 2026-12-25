# Compatibilité, évolutivité et maintenance

## Éléments réutilisables

Les migrations versionnées et contraintes SQL existent; academic_policy_profiles conserve version/portée et snapshots de frais/bulletins existent. Ces éléments permettent de faire évoluer les domaines sans créer un fork complet par école.

## Lacunes observées dans la personnalisation

- migration 085 stocke la définition custom dans fields_json/related_modules_json sans schema_version, version, updated_by, status ou effective interval identifiés.
- API custom expose création mais pas update de définition; aucune migration de définition custom ni transformation de champ n'a été identifiée.
- Pas de validateur de compatibilité pré-déploiement parcourant les configurations tenant.
- Pas d'export/import déclaré pour la portabilité.
- Erreurs d'obsolescence par paramètre, politique de dépréciation ou télémétrie de compatibilité non trouvées.

## Réduire le risque de forks par école

1. Paramétrer des points d'extension bornés et typés dans les bounded contexts existants.
2. Versionner le schema des configurations et publier un catalogue de capacités prises en charge.
3. Fournir des presets réutilisables, pas du code par tenant.
4. Mesurer configurations actives, compatibilité et abandon; interdire les hooks arbitraires.
5. Déprécier en deux temps : avertir, outil de migration, puis bloquer si l'invariant serait enfreint.
6. Chaque release doit calculer compatibilité sur toutes les configurations dans un environnement de recette synthétique/isolé et donner un rapport exportable.

## Migration de configuration cible

Input schema version N → détecteur sans écriture → plan de transformation → preview diff → validation domaine → approbation → publication atomique N+1 → conservation de l'ancien manifeste. En erreur, la version active reste intacte. Rollback applicatif = version précédente comme nouvelle publication, pas baisse destructive de version.

## SLO/observabilité requis

Métriques sans données sensibles : configs par statut/version, migrations réussies/échouées, erreurs validation, preview latence, publications/rollback et incompatibilités. Traces corrélées à un config_id opaque et tenant; pas de JSON sensible dans logs. Définir objectifs seulement après mesure.

## Statut

Mécanismes généraux de migration de base : DOCUMENTED/implémentés par migrations. Gouvernance des versions de configurations custom : NOT_FOUND. Compatibilité en mise à jour et preuve opérée : NOT_TESTED.
