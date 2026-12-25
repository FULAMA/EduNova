# Audit UX et constructeurs

## Trois niveaux d'expérience

| Niveau | Ce qui existe/recommandé | Limite ou protection |
|---|---|---|
| 1 — quotidien simple | écrans spécialisés : AcademicSetupPage, FinancePage, StaffHRPage, DashboardPage | utilisateur ordinaire ne doit pas voir les options de configuration; UX réelle non observée |
| 2 — configuration guidée | SchoolBrandingPage, AcademicPolicySection, ModuleBuilder guident des changements précis | assistants séparés, couverture inégale; pas de prévisualisation commune, rollback ou aide contextuelle généralisée |
| 3 — avancé | API typées et rôles ADMIN/DIRECTION; modules personnalisés limités | aucune console avancée avec documentation de schéma/compatibilité/export n'a été identifiée; pas d'accès code libre à introduire |

## Inventaire des constructeurs recherchés

| Constructeur | Réalité actuelle |
|---|---|
| Form Builder | ModuleBuilder crée une fiche indépendante avec 5 types. Ce n'est pas le Form Builder du cœur métier. |
| Workflow Builder | NOT_FOUND; flux d'admission, secrétariat, RH et délibération implémentés spécifiquement. |
| Report Builder | NOT_FOUND; états financiers/rapports spécialisés existent. |
| Dashboard Builder | NOT_FOUND; dashboard direction a un endpoint et des métriques définies. |
| Document Template Builder | NOT_FOUND; renderer PDF de bulletins et branding sont définis par code. |
| Notification Rules Builder | NOT_FOUND; fournisseurs/adaptateurs ne suffisent pas à prouver une interface de règles. |
| Custom Fields Builder | PARTIAL : ModuleBuilder crée les champs des custom modules, pas un champ intégré aux dossiers élèves/frais/RH. |
| API/Webhook Configuration | NOT_FOUND côté tenant; connecteurs configurés dans l'application. |

## UX de modules custom

frontend/src/features/custom-modules/ModuleBuilder.tsx demande une intention, affiche une proposition locale ou IA, permet de corriger nom, description, champs, types, relations et modules associés, puis crée le module. Le serveur src/presentation/api/routes/custom_modules.py exige un rôle ADMIN ou DIRECTION et CustomModules valide structure, type, source et tenant. C'est une vraie interface et API implémentées selon le code, mais non exécutées pendant cet audit.

Limites déduites des contrôles présents : maximum 24 champs; types text/number/date/boolean/relation; pas de modification ultérieure de définition, champ calculé, règle conditionnelle, ordre configurable au-delà du formulaire, historique, suppression ou export repéré. Chaque fiche est une donnée séparée et ne modifie pas le schéma élève ou facture.

## Recommandations de simplicité

- Mode simple par défaut, choix « Configurer l'établissement » réservé aux personnes habilitées.
- Assistant par tâche avec effets, portée et exemples, jamais panneau de paramètres exhaustif.
- Résumé avant publication, validation compréhensible et prévisualisation réversible.
- Afficher clairement si la personnalisation crée un espace annexe ou change un vrai champ métier.
- Texte accessible, navigation clavier, petits écrans et réseau intermittent; preuve par tests utilisateurs, non par inspection CSS.

## Statut UX

Présence de composants : vérifiable statiquement. Succès de tâches, clarté d'erreur, responsive, accessibilité et adoption : NOT_TESTED faute d'observation navigateur/utilisateur.
