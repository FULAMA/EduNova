from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStaffPayrollRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def list_staff(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT id, user_id, first_name, last_name, staff_code, position,
                          department, employment_status
                   FROM staff_profiles WHERE tenant_id = ? AND employment_status = 'ACTIVE'
                   ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE""",
                (str(tenant_id),),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_run(self, tenant_id: UUID, actor_id: UUID, data: dict) -> dict:
        if not data["label"].strip():
            raise ValueError("Le libellé de la période est obligatoire.")
        start = date.fromisoformat(data["period_start"])
        end = date.fromisoformat(data["period_end"])
        if end < start:
            raise ValueError("La date de fin doit être postérieure à la date de début.")
        lines = data["lines"]
        if not lines:
            raise ValueError("Saisissez un montant net pour au moins un employé.")
        seen: set[str] = set()
        for line in lines:
            profile_id = str(line["staff_profile_id"])
            amount = Decimal(str(line["net_amount"]))
            if amount <= 0:
                raise ValueError("Chaque montant net doit être supérieur à zéro.")
            if line["currency"] not in {"USD", "CDF"}:
                raise ValueError("Devise invalide.")
            if profile_id in seen:
                raise ValueError("Un employé ne peut apparaître qu’une fois dans une période.")
            seen.add(profile_id)

        run_id = uuid4()
        created_at = datetime.now().astimezone()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """INSERT INTO staff_pay_runs
                       (id, tenant_id, label, period_start, period_end, status, created_by, created_at)
                       VALUES (?, ?, ?, ?, ?, 'DRAFT', ?, ?)""",
                    (str(run_id), str(tenant_id), data["label"].strip(), start.isoformat(),
                     end.isoformat(), str(actor_id), created_at.isoformat()),
                )
            except Exception as exc:
                if "UNIQUE constraint failed" in str(exc):
                    raise ValueError("Une période de paie porte déjà ce libellé.") from exc
                raise
            for line in lines:
                profile_id = str(line["staff_profile_id"])
                profile = connection.execute(
                    """SELECT id FROM staff_profiles WHERE tenant_id = ? AND id = ?
                       AND employment_status = 'ACTIVE'""",
                    (str(tenant_id), profile_id),
                ).fetchone()
                if profile is None:
                    raise LookupError("Un employé actif sélectionné est introuvable.")
                connection.execute(
                    """INSERT INTO staff_pay_run_lines
                       (id, tenant_id, pay_run_id, staff_profile_id, net_amount, currency, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (str(uuid4()), str(tenant_id), str(run_id), profile_id,
                     str(Decimal(str(line["net_amount"]))), line["currency"], created_at.isoformat()),
                )
        return self.get_run(tenant_id, run_id)

    def publish_run(self, tenant_id: UUID, run_id: UUID, actor_id: UUID) -> dict:
        published_at = datetime.now().astimezone()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = connection.execute(
                "SELECT * FROM staff_pay_runs WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(run_id)),
            ).fetchone()
            if run is None:
                raise LookupError("Période de paie introuvable.")
            if run["status"] != "DRAFT":
                raise ValueError("Cette période de paie est déjà publiée.")
            connection.execute(
                """UPDATE staff_pay_runs SET status = 'PUBLISHED', published_by = ?, published_at = ?
                   WHERE tenant_id = ? AND id = ?""",
                (str(actor_id), published_at.isoformat(), str(tenant_id), str(run_id)),
            )
        return self.get_run(tenant_id, run_id)

    def update_draft_line(
        self, tenant_id: UUID, line_id: UUID, net_amount: Decimal,
        currency: str, reason: str, actor_id: UUID,
    ) -> dict:
        amount = Decimal(str(net_amount)).quantize(Decimal("0.01"))
        if amount <= 0:
            raise ValueError("Le montant net doit être supérieur à zéro.")
        if currency not in {"USD", "CDF"}:
            raise ValueError("Devise invalide.")
        if not reason.strip():
            raise ValueError("Le motif de modification est obligatoire.")
        now = datetime.now().astimezone()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            line = connection.execute(
                """SELECT l.*, r.status AS run_status FROM staff_pay_run_lines l
                   JOIN staff_pay_runs r ON r.tenant_id = l.tenant_id AND r.id = l.pay_run_id
                   WHERE l.tenant_id = ? AND l.id = ?""",
                (str(tenant_id), str(line_id)),
            ).fetchone()
            if line is None:
                raise LookupError("Ligne de paie introuvable.")
            if line["run_status"] != "DRAFT":
                raise ValueError("Le net ne peut être modifié qu’avant la publication.")
            previous = Decimal(str(line["net_amount"]))
            if previous == amount and line["currency"] == currency:
                raise ValueError("Le nouveau net et la devise sont identiques à la valeur actuelle.")
            connection.execute(
                """INSERT INTO staff_pay_run_line_changes
                   (id, tenant_id, pay_run_line_id, previous_net_amount, previous_currency,
                    new_net_amount, new_currency, reason, changed_by, changed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(uuid4()), str(tenant_id), str(line_id), str(previous), line["currency"],
                 str(amount), currency, reason.strip(), str(actor_id), now.isoformat()),
            )
            connection.execute(
                """UPDATE staff_pay_run_lines SET net_amount = ?, currency = ?
                   WHERE tenant_id = ? AND id = ?""",
                (str(amount), currency, str(tenant_id), str(line_id)),
            )
            run_id = UUID(line["pay_run_id"])
        return self.get_run(tenant_id, run_id)

    def list_runs(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                "SELECT id FROM staff_pay_runs WHERE tenant_id = ? ORDER BY period_start DESC, created_at DESC LIMIT 100",
                (str(tenant_id),),
            ).fetchall()
        return [self.get_run(tenant_id, UUID(row["id"])) for row in rows]

    def get_run(self, tenant_id: UUID, run_id: UUID) -> dict:
        with self._database.connect() as connection:
            run = connection.execute(
                "SELECT * FROM staff_pay_runs WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(run_id)),
            ).fetchone()
            if run is None:
                raise LookupError("Période de paie introuvable.")
            lines = connection.execute(
                """SELECT l.*, p.first_name, p.last_name, p.staff_code, p.position
                   FROM staff_pay_run_lines l
                   JOIN staff_profiles p ON p.tenant_id = l.tenant_id AND p.id = l.staff_profile_id
                   WHERE l.tenant_id = ? AND l.pay_run_id = ?
                   ORDER BY p.last_name COLLATE NOCASE, p.first_name COLLATE NOCASE""",
                (str(tenant_id), str(run_id)),
            ).fetchall()
            result = dict(run)
            result_lines = []
            for line in lines:
                disbursements = connection.execute(
                    """SELECT d.*, CASE WHEN EXISTS (
                              SELECT 1 FROM staff_payroll_disbursement_reversals r
                              WHERE r.tenant_id = d.tenant_id AND r.disbursement_id = d.id
                            ) THEN 1 ELSE 0 END AS reversed
                       FROM staff_payroll_disbursements d
                       WHERE d.tenant_id = ? AND d.pay_run_line_id = ?
                       ORDER BY d.confirmed_at, d.id""",
                    (str(tenant_id), line["id"]),
                ).fetchall()
                net_paid = sum(
                    (Decimal(str(row["amount"])) for row in disbursements if not row["reversed"]),
                    Decimal("0.00"),
                )
                net_amount = Decimal(str(line["net_amount"]))
                remaining = max(Decimal("0.00"), net_amount - net_paid)
                payment_status = (
                    "EN_ORDRE" if remaining == 0
                    else "PARTIELLEMENT_PAYE" if net_paid > 0
                    else "A_PAYER"
                )
                result_lines.append({
                    **dict(line), "net_amount": str(net_amount), "amount_paid": str(net_paid),
                    "amount_remaining": str(remaining), "payment_status": payment_status,
                    "disbursements": [dict(row) for row in disbursements],
                })
            result["lines"] = result_lines
        return result

    def record_disbursement(
        self, tenant_id: UUID, line_id: UUID, amount: Decimal, currency: str,
        idempotency_key: str, actor_id: UUID,
    ) -> dict:
        if amount <= 0:
            raise ValueError("Le montant versé doit être supérieur à zéro.")
        if currency not in {"USD", "CDF"}:
            raise ValueError("Devise invalide.")
        if not idempotency_key.strip():
            raise ValueError("La clé d’idempotence est obligatoire.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM staff_payroll_disbursements WHERE tenant_id = ? AND idempotency_key = ?",
                (str(tenant_id), idempotency_key.strip()),
            ).fetchone()
            if existing is not None:
                if (existing["pay_run_line_id"], existing["amount"], existing["currency"]) != (str(line_id), str(amount), currency):
                    raise ValueError("Cette clé de confirmation a déjà servi à une autre opération.")
                return dict(existing)
            line = connection.execute(
                """SELECT l.*, r.status AS run_status FROM staff_pay_run_lines l
                   JOIN staff_pay_runs r ON r.tenant_id = l.tenant_id AND r.id = l.pay_run_id
                   WHERE l.tenant_id = ? AND l.id = ?""",
                (str(tenant_id), str(line_id)),
            ).fetchone()
            if line is None:
                raise LookupError("Ligne de paie introuvable.")
            if line["run_status"] != "PUBLISHED":
                raise ValueError("La période doit être publiée avant de confirmer un versement.")
            if line["currency"] != currency:
                raise ValueError("La devise du versement ne correspond pas au net à payer.")
            rows = connection.execute(
                """SELECT d.amount, EXISTS (SELECT 1 FROM staff_payroll_disbursement_reversals r
                            WHERE r.tenant_id = d.tenant_id AND r.disbursement_id = d.id) AS reversed
                   FROM staff_payroll_disbursements d
                   WHERE d.tenant_id = ? AND d.pay_run_line_id = ?""",
                (str(tenant_id), str(line_id)),
            ).fetchall()
            already_paid = sum(
                (Decimal(str(row["amount"])) for row in rows if not row["reversed"]),
                Decimal("0.00"),
            )
            remaining = Decimal(str(line["net_amount"])) - already_paid
            if amount > remaining:
                raise ValueError("Le versement dépasse le solde net restant.")
            disbursement_id = uuid4()
            confirmed_at = datetime.now().astimezone()
            receipt = f"PAY-{tenant_id.hex[:8]}-{disbursement_id.hex[:12]}"
            connection.execute(
                """INSERT INTO staff_payroll_disbursements
                   (id, tenant_id, pay_run_line_id, amount, currency, payment_method,
                    idempotency_key, receipt_number, confirmed_by, confirmed_at)
                   VALUES (?, ?, ?, ?, ?, 'CASH', ?, ?, ?, ?)""",
                (str(disbursement_id), str(tenant_id), str(line_id), str(amount), currency,
                 idempotency_key.strip(), receipt, str(actor_id), confirmed_at.isoformat()),
            )
            row = connection.execute(
                "SELECT * FROM staff_payroll_disbursements WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(disbursement_id)),
            ).fetchone()
        return dict(row)

    def reverse_disbursement(self, tenant_id: UUID, disbursement_id: UUID, reason: str, actor_id: UUID) -> dict:
        if not reason.strip():
            raise ValueError("Le motif de correction est obligatoire.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM staff_payroll_disbursements WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(disbursement_id)),
            ).fetchone()
            if row is None:
                raise LookupError("Versement de paie introuvable.")
            if connection.execute(
                "SELECT 1 FROM staff_payroll_disbursement_reversals WHERE tenant_id = ? AND disbursement_id = ?",
                (str(tenant_id), str(disbursement_id)),
            ).fetchone():
                raise ValueError("Ce versement a déjà été corrigé.")
            reversal_id = uuid4()
            reversed_at = datetime.now().astimezone()
            connection.execute(
                """INSERT INTO staff_payroll_disbursement_reversals
                   (id, tenant_id, disbursement_id, reason, reversed_by, reversed_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(reversal_id), str(tenant_id), str(disbursement_id), reason.strip(),
                 str(actor_id), reversed_at.isoformat()),
            )
            result = connection.execute(
                "SELECT * FROM staff_payroll_disbursement_reversals WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(reversal_id)),
            ).fetchone()
        return dict(result)
