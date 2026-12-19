import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4


class SQLiteFinancialIntelligenceRepository:
    def __init__(self, database):
        self._database = database

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def get_summary(self, tenant_id: UUID) -> dict:
        now = self._now()
        today = now.date()
        month_start = today.replace(day=1)
        history_start = (month_start - timedelta(days=1)).replace(day=1)
        history_start = (history_start - timedelta(days=1)).replace(day=1)
        history_start = (history_start - timedelta(days=1)).replace(day=1)
        forecast_end = today + timedelta(days=90)

        with self._database.connect() as conn:
            history_rows = conn.execute(
                """WITH cash_entries AS (
                     SELECT substr(recorded_at,1,7) AS month,currency,
                            SUM(CAST(amount AS REAL)) AS amount
                     FROM billing_payments
                     WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED' AND recorded_at>=?
                     GROUP BY substr(recorded_at,1,7),currency
                     UNION ALL
                     SELECT substr(recorded_at,1,7) AS month,currency,
                            -SUM(CAST(amount AS REAL)) AS amount
                     FROM billing_counter_entries
                     WHERE tenant_id=? AND recorded_at>=?
                     GROUP BY substr(recorded_at,1,7),currency
                   )
                   SELECT month,currency,SUM(amount) AS net_inflow
                   FROM cash_entries GROUP BY month,currency ORDER BY month,currency""",
                (str(tenant_id), history_start.isoformat(), str(tenant_id), history_start.isoformat()),
            ).fetchall()
            receivable_rows = conn.execute(
                """WITH paid AS (
                     SELECT charge_id,SUM(CAST(amount AS REAL)) AS total
                     FROM billing_payments WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED'
                     GROUP BY charge_id
                   ), reversed AS (
                     SELECT p.charge_id,SUM(CAST(e.amount AS REAL)) AS total
                     FROM billing_counter_entries e
                     JOIN billing_payments p ON p.tenant_id=e.tenant_id AND p.id=e.original_payment_id
                     WHERE e.tenant_id=? GROUP BY p.charge_id
                   )
                   SELECT c.currency,substr(c.due_date,1,7) AS due_month,
                          SUM(CASE WHEN CAST(c.amount AS REAL)-COALESCE(p.total,0)+COALESCE(r.total,0)>0
                              THEN CAST(c.amount AS REAL)-COALESCE(p.total,0)+COALESCE(r.total,0) ELSE 0 END) AS remaining,
                          COUNT(*) AS charges
                   FROM billing_charges c
                   LEFT JOIN paid p ON p.charge_id=c.id
                   LEFT JOIN reversed r ON r.charge_id=c.id
                   WHERE c.tenant_id=? AND c.lifecycle_status IN ('OPEN','PARTIALLY_PAID') AND c.due_date>=? AND c.due_date<=?
                   GROUP BY c.currency,substr(c.due_date,1,7) ORDER BY due_month,currency""",
                (str(tenant_id), str(tenant_id), str(tenant_id), today.isoformat(), forecast_end.isoformat()),
            ).fetchall()
            anomalies = conn.execute(
                """WITH paid AS (
                     SELECT charge_id,SUM(CAST(amount AS REAL)) AS total
                     FROM billing_payments WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED'
                     GROUP BY charge_id
                   ), reversed AS (
                     SELECT p.charge_id,SUM(CAST(e.amount AS REAL)) AS total
                     FROM billing_counter_entries e
                     JOIN billing_payments p ON p.tenant_id=e.tenant_id AND p.id=e.original_payment_id
                     WHERE e.tenant_id=? GROUP BY p.charge_id
                   )
                   SELECT
                     SUM(CASE WHEN CAST(c.amount AS REAL)-COALESCE(p.total,0)+COALESCE(r.total,0)<0 THEN 1 ELSE 0 END) AS overpaid,
                     SUM(CASE WHEN EXISTS (
                       SELECT 1 FROM billing_payments bp WHERE bp.tenant_id=c.tenant_id
                         AND bp.charge_id=c.id AND bp.status='CONFIRMED' AND bp.lifecycle_status='CONFIRMED' AND bp.currency<>c.currency
                     ) THEN 1 ELSE 0 END) AS currency_mismatch
                   FROM billing_charges c
                   LEFT JOIN paid p ON p.charge_id=c.id
                   LEFT JOIN reversed r ON r.charge_id=c.id
                   WHERE c.tenant_id=? AND c.lifecycle_status NOT IN ('CANCELLED','WRITTEN_OFF')""",
                (str(tenant_id), str(tenant_id), str(tenant_id)),
            ).fetchone()
            missing_receipts = conn.execute(
                """SELECT COUNT(*) AS total FROM billing_payments
                   WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED'
                     AND (receipt_number IS NULL OR TRIM(receipt_number)='')""",
                (str(tenant_id),),
            ).fetchone()

        history: dict[str, dict[str, float]] = defaultdict(dict)
        for row in history_rows:
            history[str(row["currency"])][str(row["month"])] = float(row["net_inflow"] or 0)
        months = []
        cursor = history_start
        while cursor < month_start:
            months.append(cursor.strftime("%Y-%m"))
            cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        forecast = {}
        for currency, month_values in history.items():
            observed = [month_values.get(month, 0.0) for month in months]
            if len(months) < 3:
                continue
            average = sum(observed) / len(months)
            months_with_activity = sum(1 for value in observed if value != 0)
            forecast[currency] = {
                "historical_months": len(months),
                "historical_months_with_activity": months_with_activity,
                "historical_net_inflow": {month: round(month_values.get(month, 0.0), 2) for month in months},
                "monthly_run_rate_estimate": round(average, 2),
                "next_90_days_run_rate_estimate": round(average * 3, 2),
                "confidence": "INDICATIVE" if months_with_activity == 3 else "LOW",
            }
        receivables = [
            {"currency": str(row["currency"]), "due_month": str(row["due_month"]),
             "remaining": round(float(row["remaining"] or 0), 2), "charge_count": int(row["charges"])}
            for row in receivable_rows
        ]
        return {
            "generated_at": now.isoformat(),
            "forecast_method": "THREE_COMPLETE_MONTH_NET_CASH_INFLOW_RUN_RATE",
            "forecast_is_bank_balance": False,
            "forecast_by_currency": forecast,
            "receivables_due_next_90_days": receivables,
            "anomalies": {
                "overpaid_charges": int(anomalies["overpaid"] or 0),
                "payment_currency_mismatches": int(anomalies["currency_mismatch"] or 0),
                "confirmed_payments_without_receipt_number": int(missing_receipts["total"] or 0),
            },
            "limitations": [
                "Prévision indicative basée sur les encaissements nets des trois derniers mois complets.",
                "Aucun solde bancaire d'ouverture ni mouvement bancaire externe n'est disponible.",
                "Les anomalies signalent des écarts à examiner et ne corrigent aucune écriture.",
            ],
        }

    def import_statement(self, tenant_id: UUID, actor_id: UUID, source_name: str, rows: list[dict]) -> dict:
        if not source_name.strip() or len(source_name) > 180 or not rows or len(rows) > 500:
            raise ValueError("Nom du relevé ou nombre de lignes invalide (1 à 500 lignes).")
        normalized = []
        for index, row in enumerate(rows, start=1):
            try:
                amount = Decimal(str(row["amount"]))
                transaction_date = date.fromisoformat(str(row["transaction_date"]))
            except (KeyError, InvalidOperation, ValueError) as exc:
                raise ValueError(f"Ligne {index}: montant ou date invalide.") from exc
            currency = str(row.get("currency", "")).strip().upper()
            if not amount.is_finite():
                raise ValueError(f"Ligne {index}: montant non fini.")
            try:
                normalized_amount = amount.quantize(Decimal("0.01"))
            except InvalidOperation as exc:
                raise ValueError(f"Ligne {index}: montant invalide.") from exc
            if (amount != normalized_amount or len(currency) != 3
                    or not currency.isascii() or not currency.isalpha()):
                raise ValueError(f"Ligne {index}: montant (2 décimales maximum) ou devise invalide.")
            reference = str(row.get("external_reference") or "").strip()[:120] or None
            description = str(row.get("description") or "").strip()[:500] or None
            normalized.append({
                "external_reference": reference, "amount": str(amount.quantize(Decimal("0.01"))),
                "currency": currency, "transaction_date": transaction_date.isoformat(),
                "description": description,
            })
        digest = hashlib.sha256(json.dumps(normalized, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        now = self._now().isoformat()
        batch_id = uuid4()
        matched = unmatched = mismatches = 0
        used_payment_ids: set[str] = set()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                duplicate = conn.execute(
                    "SELECT id FROM finance_reconciliation_batches WHERE tenant_id=? AND source_sha256=?",
                    (str(tenant_id), digest),
                ).fetchone()
                if duplicate:
                    raise ValueError("Ce relevé a déjà été importé.")
                conn.execute(
                    """INSERT INTO finance_reconciliation_batches
                       (id,tenant_id,imported_by,source_name,source_sha256,row_count,created_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (str(batch_id), str(tenant_id), str(actor_id), source_name.strip(), digest, len(normalized), now),
                )
                for row_number, item in enumerate(normalized, start=1):
                    status, payment_id, reason = self._match_statement_row(
                        conn, tenant_id, item, used_payment_ids
                    )
                    if payment_id:
                        used_payment_ids.add(payment_id)
                    if status in {"MATCHED", "MATCHED_BY_AMOUNT_DATE"}:
                        matched += 1
                    elif status in {"AMOUNT_MISMATCH", "CURRENCY_MISMATCH", "DATE_MISMATCH"}:
                        mismatches += 1
                    else:
                        unmatched += 1
                    conn.execute(
                        """INSERT INTO finance_reconciliation_items
                           (id,tenant_id,batch_id,row_number,external_reference,amount,currency,
                            transaction_date,description,match_status,matched_payment_id,match_reason,created_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (str(uuid4()), str(tenant_id), str(batch_id), row_number,
                         item["external_reference"], item["amount"], item["currency"],
                         item["transaction_date"], item["description"], status, payment_id, reason, now),
                    )
                conn.execute(
                    """UPDATE finance_reconciliation_batches SET matched_count=?,unmatched_count=?,mismatch_count=?
                       WHERE tenant_id=? AND id=?""",
                    (matched, unmatched, mismatches, str(tenant_id), str(batch_id)),
                )
                conn.execute(
                    """INSERT INTO finance_reconciliation_audit
                       (id,tenant_id,batch_id,actor_user_id,action,details_json,occurred_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (str(uuid4()), str(tenant_id), str(batch_id), str(actor_id), "STATEMENT_IMPORTED",
                     json.dumps({"rows": len(normalized), "matched": matched, "unmatched": unmatched,
                                 "mismatches": mismatches}, ensure_ascii=False), now),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_batch(tenant_id, batch_id)

    @staticmethod
    def _match_statement_row(conn, tenant_id: UUID, item: dict, used_payment_ids: set[str]):
        amount = Decimal(item["amount"])
        if amount <= 0:
            return "UNMATCHED", None, "Les sorties de fonds ou montants nuls ne sont pas rapprochés avec les encaissements."
        candidates = []
        if item["external_reference"]:
            candidates = conn.execute(
                """SELECT id,amount,currency,recorded_at,receipt_number FROM billing_payments
                   WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED' AND receipt_number=?""",
                (str(tenant_id), item["external_reference"]),
            ).fetchall()
        if len(candidates) > 1:
            return "AMBIGUOUS", None, "Plusieurs paiements partagent cette référence."
        if len(candidates) == 1:
            payment = candidates[0]
            if payment["id"] in used_payment_ids:
                return "AMBIGUOUS", None, "Ce paiement est déjà associé à une autre ligne de ce relevé."
            already = conn.execute(
                """SELECT 1 FROM finance_reconciliation_items
                   WHERE tenant_id=? AND matched_payment_id=?
                     AND match_status IN ('MATCHED','MATCHED_BY_AMOUNT_DATE') LIMIT 1""",
                (str(tenant_id), payment["id"]),
            ).fetchone()
            if already:
                return "ALREADY_RECONCILED", payment["id"], "Ce paiement a déjà été rapproché dans un autre relevé."
            if Decimal(str(payment["amount"])) != amount:
                return "AMOUNT_MISMATCH", payment["id"], "La référence correspond mais le montant diffère."
            if str(payment["currency"]).upper() != item["currency"]:
                return "CURRENCY_MISMATCH", payment["id"], "La référence correspond mais la devise diffère."
            payment_date = date.fromisoformat(str(payment["recorded_at"])[:10])
            statement_date = date.fromisoformat(item["transaction_date"])
            if abs((payment_date - statement_date).days) > 1:
                return "DATE_MISMATCH", payment["id"], "La référence, le montant et la devise correspondent mais la date diffère de plus d'un jour."
            return "MATCHED", payment["id"], "Référence, montant, devise et date concordent."
        target_date = date.fromisoformat(item["transaction_date"])
        start = (target_date - timedelta(days=1)).isoformat()
        end = (target_date + timedelta(days=1)).isoformat()
        candidates = conn.execute(
            """SELECT id FROM billing_payments
               WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED' AND currency=?
                 AND CAST(amount AS REAL)=CAST(? AS REAL)
                 AND substr(recorded_at,1,10)>=? AND substr(recorded_at,1,10)<=?""",
            (str(tenant_id), item["currency"], item["amount"], start, end),
        ).fetchall()
        candidates = [candidate for candidate in candidates if candidate["id"] not in used_payment_ids]
        if len(candidates) == 1:
            already = conn.execute(
                """SELECT 1 FROM finance_reconciliation_items
                   WHERE tenant_id=? AND matched_payment_id=?
                     AND match_status IN ('MATCHED','MATCHED_BY_AMOUNT_DATE') LIMIT 1""",
                (str(tenant_id), candidates[0]["id"]),
            ).fetchone()
            if already:
                return "ALREADY_RECONCILED", candidates[0]["id"], "Ce paiement a déjà été rapproché dans un autre relevé."
            return "MATCHED_BY_AMOUNT_DATE", candidates[0]["id"], "Correspondance unique par montant, devise et date ±1 jour; référence non concordante."
        if len(candidates) > 1:
            return "AMBIGUOUS", None, "Plusieurs paiements ont le même montant, la même devise et une date proche."
        return "UNMATCHED", None, "Aucun paiement confirmé correspondant n'a été trouvé."

    def list_batches(self, tenant_id: UUID, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Limite invalide.")
        with self._database.connect() as conn:
            rows = conn.execute(
                """SELECT id,source_name,row_count,matched_count,unmatched_count,mismatch_count,created_at
                   FROM finance_reconciliation_batches WHERE tenant_id=? ORDER BY created_at DESC LIMIT ?""",
                (str(tenant_id), limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_batch(self, tenant_id: UUID, batch_id: UUID) -> dict:
        with self._database.connect() as conn:
            batch = conn.execute(
                """SELECT id,source_name,row_count,matched_count,unmatched_count,mismatch_count,created_at
                   FROM finance_reconciliation_batches WHERE tenant_id=? AND id=?""",
                (str(tenant_id), str(batch_id)),
            ).fetchone()
            if batch is None:
                raise LookupError("Lot de rapprochement introuvable.")
            items = conn.execute(
                """SELECT row_number,external_reference,amount,currency,transaction_date,description,
                          match_status,matched_payment_id,match_reason
                   FROM finance_reconciliation_items WHERE tenant_id=? AND batch_id=? ORDER BY row_number""",
                (str(tenant_id), str(batch_id)),
            ).fetchall()
        return {**dict(batch), "items": [dict(item) for item in items]}
