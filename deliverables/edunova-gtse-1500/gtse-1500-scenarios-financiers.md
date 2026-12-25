# GTSE-1500 — Scénarios financiers et comptables

## GTSE-FIN01 Frais et facturation

Comptable draft: fee code/name, category, amount/currency, applicability, due dates, scholarships/discounts/exemptions, effective dates/version. Approver publie; preview environ 1500 assignments, puis charge par élève avec snapshot. Catalogue, dette, encaissement, allocation et ledger sont distincts.

## GTSE-FIN02 Versements et reçus

Charge 100 USD; versements 40 puis 60 USD; chaque opération porte idempotency key, cashier/till/date/currency/reference. Payment = mouvement; allocation lie paiement à dette. Balance passe 60 à 0. CDF reste balance séparée. Reçu unique immuable; replay retourne même receipt. Imputation multiple affichée et approuvée, sans oldest-first implicite.

## GTSE-FIN03 USD/CDF, FX

Rapports groupés par monnaie. FX exige transaction séparée avec taux/source/date/approbation et journal équilibré; pas d'addition directe USD+C DF ni taux supposé.

## GTSE-FIN04 Caisse

Cashier ouvre till session, vérifie élève/frais/montant/devise, encaisse puis émet reçu. Daily close compare cash attendu/physique, documente variance et approbations; snapshots close immuables. Le rapport liste paiements, allocations, reversals/refunds et date. Caisse ne modifie pas fee catalogue.

## GTSE-FIN05 Corrections et impayés

Erreur après reçu → reversal lié au reçu d'origine, motif, approbateur; remboursement est outflow séparé. Après close, adjustment contrôlé. Bourse/exemption n'est pas paiement. Solde overdue par due date/TZ/policy. Relance destinataire/canal approuvé. Bank/provider matching stage non rapprochés; aucun auto-match au seul nom.

Plan comptable, impôts, FX, numérotation légale, fiscal year, paie/taxes et cash-control exigent accountant/legal local. Invariants: allocation ≤ payment; devise match; refund ≤ net captured; receipt idempotent; chaque mutation financière auditée.
