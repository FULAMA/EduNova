# Scénario C — revue stratégique indépendante

## Résultat arithmétique

Le vecteur R1 est : `2, 5, 7, 5, 7, 4, 6, 5, 6, 4, 5, 7, 8, 7, 6, 5, 3, 4, 2, 2`. Les 20 poids sont positifs et leur somme est **100**. Le calcul est confirmé.

## Revue des arbitrages

Le scénario augmente ou maintient plusieurs capacités jugées stratégiques par R1, dont multi-tenant (8), sécurité (7), intégrité (6), disponibilité (6), UX (5) et interopérabilité (5). Il réduit notamment présence hors ligne et extensibilité (2 chacune), ainsi que ressources (2). Cette distribution est cohérente avec une priorité donnée à l’exploitation sûre d’un ERP multi-école, mais cette cohérence relève d’un jugement produit, pas d’une preuve quantitative.

Les justifications de R1 ne définissent pas de mesure permettant de conclure que 8 est préférable à 7 pour le multi-tenant, ni que 2 est suffisant pour l’offline ou les ressources. Aucun incident observé, coût de défaillance, objectif client ou benchmark indépendant n’établit ces écarts. Le scénario doit donc être présenté comme une hypothèse stratégique.

## Risques de recouvrement

- Sécurité, multi-tenant et intégrité des données peuvent compter plusieurs fois une même isolation ou un même contrôle d’accès.
- UX, couverture métier et domaines métier peuvent valoriser la même facilité d’exécution d’un workflow.
- Disponibilité, offline et mobile peuvent recouvrir la continuité d’usage pendant une coupure réseau.
- Interopérabilité et extensibilité peuvent récompenser deux fois la capacité à intégrer une source externe.

Les critères d’évaluation doivent nommer leurs frontières et exiger des preuves distinctes. Les poids ne résolvent pas un chevauchement de définition.

## Conclusion indépendante

Le total est correct; le mérite stratégique n’est pas démontré par l’arithmétique. Ne pas adopter C sans arbitrage du propriétaire produit, définitions non chevauchantes, analyse de sensibilité et ratification documentée. Aucun poids n’est ratifié par le présent audit.
