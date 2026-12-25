# GTSE-1500 — Scénarios académiques

## GTSE-ACA01 Affectations

Versionner année, périodes, classes, options, matières, coefficients/barème, arrondi et promotion. Affecter 80 enseignants par tenant/year/class/subject/période/date. Remplacement donne une affectation temporaire limitée; l'ancienne histoire n'est pas écrasée.

## GTSE-ACA02 Présences

Enseignant ouvre le roster assigné (25 élèves), choisit date/période. PRESENT/ABSENT/LATE/EXCUSED/NOT_RECORDED distincts selon vocabulaire configuré. Serveur vérifie assignment historique effectif ce jour-là, pas roster courant. Bulk submit idempotent, résultat reçu. Offline affiche « en attente sur cet appareil »; seul reçu serveur confirme. Transfer boundary et timezone exigent D1.

## GTSE-ACA03 Notes

Enseignant définit assessment dans classe/matière/période autorisées, max/weight suivant policy. Valeurs validées; absent/exempt/non noté/zéro distincts. Submit fixe une version. Concurrence sur version: un gagne, autre reçoit conflict. Correction est versionnée, motivée et approuvée.

## GTSE-ACA04 Calcul

Seuls assessments éligibles/publiés et policy applicable alimentent moyenne. Produire trace inputs, pondération, formule, arrondi, traitement notes manquantes et snapshot policy. Règle absente bloque délibération, ne crée pas zéro. Recalcul fait nouvelle version; ancien résultat reste reproductible.

## GTSE-ACA05 Délibération/bulletin

Direction prévisualise cohorte, anomalies, absences, rule version. Comité décide admitted/repeat/transfer/graduation/review selon policy école; approbations/versions. Bulletin est snapshot/hash avec audience explicite. Parent voit seulement enfant lié. Correction après publication mène à dispute/review, nouveau snapshot/errata et avis; ne réécrit pas l'ancien bulletin.

## GTSE-ACA06 Promotion

Fermer source periods/year selon policy; vérifier décisions terminales et classe cible. Preview compte 1500 outcomes. Commit crée target assignment et ferme source à date effective; replay ne double pas enrollment. Sans décision: quarantine.

Formules, promotion, calendar sont D1 par établissement; aucun standard juridique ou métier n'est inféré.
