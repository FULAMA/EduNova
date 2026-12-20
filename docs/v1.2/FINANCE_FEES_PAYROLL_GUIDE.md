# Frais scolaires et paie du personnel

## Frais des élèves

Dans **Finance → Catalogue de frais**, choisissez le montant, la devise, la classe, la période scolaire et, si nécessaire, l’échéance. **Créer et affecter aux élèves** publie le frais et crée une obligation pour chaque élève actif affecté à cette classe pour l’année correspondante. La reprise de l’action est idempotente : une même période ne crée pas deux factures pour un élève.

Les frais sont visibles dans les espaces élève et parent avec le montant dû, le montant payé, le solde et l’échéance. Un agent confirme chaque encaissement en espèces avant que le paiement et son reçu soient enregistrés. Les versements partiels sont permis; USD et CDF restent séparés.

Une exonération couvre le solde restant et exige un motif. Sa révocation est enregistrée comme une opération distincte. Les statuts affichés sont : À payer, Partiellement payé, En ordre, En retard et Exonéré.

Le rapport PDF peut être filtré par année, période scolaire, classe, frais, statut, devise et matricule. Il inclut le nom de l’école, son identifiant de tenant, son logo configuré, les montants dus, payés, exonérés et restants.

## Paie du personnel

Dans **Finance → Paie du personnel**, l’administration crée une période avec ses dates et saisit le net à payer pour chaque employé choisi. Les lignes peuvent être en USD ou CDF. Tant que la période est en brouillon, le net peut être corrigé avec un motif; chaque correction est conservée. Publier la période ouvre la saisie des versements.

La caisse saisit le montant remis en espèces, vérifie le récapitulatif puis confirme la remise. Les paiements partiels, soldes, reçus, corrections et fiches PDF restent associés à la période et à l’employé. L’export du registre affiche le net dû, les versements et les soldes.

Le net est saisi par période. Le logiciel ne calcule pas le brut, les primes, ni les retenues légales; ces montants doivent être validés par l’administration avant la création de la période.
