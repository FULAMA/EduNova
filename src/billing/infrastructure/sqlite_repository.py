from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.billing.application.service import (
    ArrearItem,
    BillingSummary,
    ClassFeeAssignmentResult,
)
from src.billing.domain.entities import (
    Charge,
    ChargeStatus,
    CounterEntry,
    FeeAssignment,
    FeeReminder,
    FeeType,
    FeeTypeStatus,
    Payment,
)
from src.billing.domain.money import Currency, Money
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)
from src.shared.domain.lifecycle import create_lifecycle_event


class SQLiteBillingRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _net_paid_by_charge(connection, tenant_id: UUID, charge_ids) -> dict[str, Decimal]:
        ids = tuple(dict.fromkeys(str(charge_id) for charge_id in charge_ids))
        totals = dict.fromkeys(ids, Decimal("0.00"))
        # SQLite's numeric sums can lose cents. Aggregate stored amounts as Decimal.
        for offset in range(0, len(ids), 500):
            batch = ids[offset:offset + 500]
            placeholders = ",".join("?" for _ in batch)
            params = (str(tenant_id), *batch)
            payments = connection.execute(
                f"SELECT charge_id, amount FROM billing_payments "
                f"WHERE tenant_id = ? AND status = 'CONFIRMED' AND charge_id IN ({placeholders})",
                params,
            ).fetchall()
            reversals = connection.execute(
                f"SELECT p.charge_id, e.amount FROM billing_counter_entries e "
                f"JOIN billing_payments p ON p.tenant_id = e.tenant_id AND p.id = e.original_payment_id "
                f"WHERE e.tenant_id = ? AND p.charge_id IN ({placeholders})",
                params,
            ).fetchall()
            for row in payments:
                totals[row["charge_id"]] += Decimal(str(row["amount"]))
            for row in reversals:
                totals[row["charge_id"]] -= Decimal(str(row["amount"]))
        return totals

    def student_exists(self, student_id: UUID, tenant_id: UUID) -> bool:
        with self._database.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM students WHERE id = ? AND tenant_id = ? AND active = 1",
                (str(student_id), str(tenant_id)),
            ).fetchone() is not None

    def save_charge(self, charge: Charge) -> None:
        with self._database.connect() as connection:
            connection.execute(
                """INSERT INTO billing_charges
                (id, tenant_id, student_id, description, amount, currency,
                 due_date, status, lifecycle_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(charge.id), str(charge.tenant_id), str(charge.student_id),
                 charge.description, str(charge.amount.amount), charge.amount.currency.value,
                 charge.due_date.isoformat() if charge.due_date else None,
                 "CANCELLED" if charge.status is ChargeStatus.CANCELLED else "OPEN",
                 charge.status.value),
            )

    def close_charge(
        self,
        tenant_id: UUID,
        charge_id: UUID,
        action: str,
        reason: str,
        actor_id: UUID,
        actor_role: str = "ADMIN",
    ) -> Charge:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
            if row is None:
                raise LookupError("Obligation financiere introuvable dans cet etablissement.")
            current = self._charge(row)
            if action == "CANCEL":
                transitioned = current.cancel(actor_id, actor_role, reason)
            elif action == "WRITE_OFF":
                transitioned = current.write_off(actor_id, actor_role, reason)
            else:
                raise ValueError("Action de cloture financiere invalide.")
            connection.execute(
                """
                UPDATE billing_charges
                SET status = 'CANCELLED', lifecycle_status = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (transitioned.status.value, str(tenant_id), str(charge_id)),
            )
            if transitioned.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    transitioned.lifecycle_event,
                    connection,
                )
            updated = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
        return self._charge(updated)

    def create_fee_type(
        self, tenant_id, name, description, category, money, academic_period_id,
        applicability, actor_id, target_class_id=None, due_date=None,
    ):
        now = datetime.now().astimezone()
        fee_type = FeeType(
            uuid4(), tenant_id, name, description, category, money,
            academic_period_id, target_class_id, applicability, "DRAFT", 1,
            actor_id, now, now, due_date=due_date,
        )
        with self._database.connect() as connection:
            if academic_period_id is not None:
                period = connection.execute(
                    "SELECT 1 FROM academic_periods WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(academic_period_id)),
                ).fetchone()
                if period is None:
                    raise LookupError("Periode scolaire introuvable dans cet etablissement.")
            if target_class_id is not None:
                target_class = connection.execute(
                    "SELECT 1 FROM academic_classes WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(target_class_id)),
                ).fetchone()
                if target_class is None:
                    raise LookupError("Classe cible introuvable dans cet etablissement.")
            connection.execute("""INSERT INTO billing_fee_types
                (id, tenant_id, name, description, category, amount, currency, due_date,
                 academic_period_id, applicability, target_class_id, status,
                 lifecycle_status,
                 version, created_by, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(fee_type.id), str(tenant_id), name, description, category,
                 str(money.amount), money.currency.value,
                 due_date.isoformat() if due_date else None,
                 str(academic_period_id) if academic_period_id else None,
                 applicability, str(target_class_id) if target_class_id else None,
                 "DRAFT", fee_type.status.value, fee_type.version, str(actor_id),
                 now.isoformat(), now.isoformat()))
        return fee_type

    def list_fee_types(self, tenant_id):
        with self._database.connect() as connection:
            rows = connection.execute("SELECT * FROM billing_fee_types WHERE tenant_id = ? ORDER BY created_at, id", (str(tenant_id),)).fetchall()
        return tuple(self._fee_type(row) for row in rows)

    def change_fee_type_status(
        self, tenant_id, fee_type_id, status, actor_id, actor_role="ADMIN"
    ):
        with self._database.connect() as connection:
            row = connection.execute("SELECT * FROM billing_fee_types WHERE tenant_id = ? AND id = ?", (str(tenant_id), str(fee_type_id))).fetchone()
            if row is None:
                raise LookupError("Type de frais introuvable dans cet etablissement.")
            current = self._fee_type(row)
            if status == "PUBLISHED":
                transitioned = current.activate(actor_id, actor_role)
                legacy_status = "PUBLISHED"
            elif status == "ARCHIVED":
                transitioned = current.supersede(actor_id, actor_role)
                legacy_status = "ARCHIVED"
            else:
                raise ValueError("Statut de catalogue invalide.")
            if current.status is FeeTypeStatus.SUPERSEDED:
                raise ValueError("Un type de frais archive ne peut pas etre reutilise.")
            now = datetime.now().astimezone()
            connection.execute(
                """
                UPDATE billing_fee_types
                SET status = ?, lifecycle_status = ?, version = ?,
                    updated_at = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (
                    legacy_status,
                    transitioned.status.value,
                    transitioned.version,
                    now.isoformat(),
                    str(tenant_id),
                    str(fee_type_id),
                ),
            )
            if transitioned.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    transitioned.lifecycle_event,
                    connection,
                )
            updated = connection.execute("SELECT * FROM billing_fee_types WHERE tenant_id = ? AND id = ?", (str(tenant_id), str(fee_type_id))).fetchone()
        return self._fee_type(updated)

    def assign_fee_type(self, tenant_id, fee_type_id, student_id, academic_period_id, actor_id):
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            fee = connection.execute(
                "SELECT * FROM billing_fee_types WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(fee_type_id)),
            ).fetchone()
            if fee is None:
                raise LookupError("Type de frais introuvable dans cet etablissement.")
            if fee["status"] != "PUBLISHED":
                raise ValueError("Seul un type de frais publie peut etre attribue.")
            if fee["academic_period_id"] and str(academic_period_id) != fee["academic_period_id"]:
                raise ValueError("La periode ne correspond pas au type de frais.")

            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ? AND active = 1",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Eleve actif introuvable dans cet etablissement.")

            snapshot_class_id = None
            period = None
            if academic_period_id is not None:
                period = connection.execute(
                    "SELECT academic_year_id FROM academic_periods WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(academic_period_id)),
                ).fetchone()
                if period is None:
                    raise LookupError("Periode scolaire introuvable dans cet etablissement.")

            applicability = fee["applicability"]
            if applicability == "ESTABLISHMENT":
                if fee["target_class_id"] is not None:
                    raise ValueError("Un frais ETABLISSEMENT ne peut pas cibler une classe.")
            elif applicability == "CLASS":
                target_class_id = fee["target_class_id"]
                if target_class_id is None:
                    raise ValueError("Ce frais CLASS ne possede pas de classe cible.")
                if academic_period_id is None or period is None or period["academic_year_id"] is None:
                    raise ValueError("Un frais CLASS exige une periode liee a une annee scolaire.")
                target_class = connection.execute(
                    "SELECT 1 FROM academic_classes WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), target_class_id),
                ).fetchone()
                if target_class is None:
                    raise LookupError("Classe cible introuvable dans cet etablissement.")
                assignment = connection.execute(
                    """SELECT 1 FROM student_assignments
                    WHERE tenant_id = ? AND student_id = ? AND academic_class_id = ?
                      AND academic_year_id = ? AND status = 'ACTIVE'""",
                    (str(tenant_id), str(student_id), target_class_id, period["academic_year_id"]),
                ).fetchone()
                if assignment is None:
                    raise ValueError("L'eleve ne possede pas d'affectation active dans la classe cible pour cette annee scolaire.")
                snapshot_class_id = UUID(target_class_id)
            elif applicability == "STUDENT":
                if fee["target_class_id"] is not None:
                    raise ValueError("Un frais STUDENT ne peut pas cibler une classe.")
            else:
                raise ValueError("Regle d applicabilite invalide.")

            existing = connection.execute(
                """SELECT * FROM billing_fee_assignments
                WHERE tenant_id = ? AND fee_type_id = ? AND student_id = ?
                  AND COALESCE(academic_period_id, '') = COALESCE(?, '')""",
                (str(tenant_id), str(fee_type_id), str(student_id),
                 str(academic_period_id) if academic_period_id else None),
            ).fetchone()
            if existing is not None:
                return self._fee_assignment(existing)

            now = datetime.now().astimezone()
            assignment_id, charge_id = uuid4(), uuid4()
            connection.execute(
                """INSERT INTO billing_charges
                (id, tenant_id, student_id, description, amount, currency,
                 due_date, status, lifecycle_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', 'OPEN')""",
                (str(charge_id), str(tenant_id), str(student_id), fee["name"],
                 fee["amount"], fee["currency"], fee["due_date"]),
            )
            connection.execute("""INSERT INTO billing_fee_assignments
                (id, tenant_id, fee_type_id, fee_type_version, student_id, academic_period_id,
                 charge_id, created_by, created_at, snapshot_name, snapshot_description,
                 snapshot_category, snapshot_applicability, amount, currency, snapshot_class_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(assignment_id), str(tenant_id), str(fee_type_id), fee["version"],
                 str(student_id), str(academic_period_id) if academic_period_id else None,
                 str(charge_id), str(actor_id), now.isoformat(), fee["name"],
                 fee["description"], fee["category"], fee["applicability"],
                 fee["amount"], fee["currency"],
                 str(snapshot_class_id) if snapshot_class_id else None))
            row = connection.execute(
                "SELECT * FROM billing_fee_assignments WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(assignment_id)),
            ).fetchone()
        return self._fee_assignment(row)


    def assign_fee_type_to_class(
        self,
        tenant_id: UUID,
        fee_type_id: UUID,
        class_id: UUID,
        academic_period_id: UUID,
        actor_id: UUID,
    ) -> ClassFeeAssignmentResult:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            fee = connection.execute(
                "SELECT * FROM billing_fee_types WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(fee_type_id)),
            ).fetchone()
            if fee is None:
                raise LookupError("Type de frais introuvable dans cet etablissement.")
            if fee["status"] != "PUBLISHED":
                raise ValueError("Seul un type de frais publie peut etre attribue.")
            if fee["academic_period_id"] and str(academic_period_id) != fee["academic_period_id"]:
                raise ValueError("La periode ne correspond pas au type de frais.")

            if fee["applicability"] == "CLASS":
                if fee["target_class_id"] and str(fee["target_class_id"]) != str(class_id):
                    raise ValueError("La classe specifiee ne correspond pas a la classe cible du type de frais.")

            target_class = connection.execute(
                "SELECT 1 FROM academic_classes WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(class_id)),
            ).fetchone()
            if target_class is None:
                raise LookupError("Classe cible introuvable dans cet etablissement.")

            period = connection.execute(
                "SELECT academic_year_id FROM academic_periods WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(academic_period_id)),
            ).fetchone()
            if period is None:
                raise LookupError("Periode scolaire introuvable dans cet etablissement.")
            academic_year_id = period["academic_year_id"]
            if academic_year_id is None:
                raise ValueError("La periode scolaire doit etre liee a une annee scolaire.")

            rows = connection.execute(
                """SELECT DISTINCT sa.student_id, s.last_name, s.first_name
                   FROM student_assignments sa
                   JOIN students s ON s.id = sa.student_id AND s.tenant_id = sa.tenant_id
                   WHERE sa.tenant_id = ?
                     AND sa.academic_class_id = ?
                     AND sa.academic_year_id = ?
                     AND sa.status = 'ACTIVE'
                     AND s.active = 1
                   ORDER BY s.last_name, s.first_name""",
                (str(tenant_id), str(class_id), str(academic_year_id)),
            ).fetchall()

            total_eligible = len(rows)
            assigned_count = 0
            already_assigned_count = 0
            assignments = []

            now = datetime.now().astimezone()
            for r in rows:
                st_id = r["student_id"]
                existing = connection.execute(
                    """SELECT * FROM billing_fee_assignments
                    WHERE tenant_id = ? AND fee_type_id = ? AND student_id = ?
                      AND COALESCE(academic_period_id, '') = COALESCE(?, '')""",
                    (str(tenant_id), str(fee_type_id), str(st_id), str(academic_period_id)),
                ).fetchone()

                if existing is not None:
                    already_assigned_count += 1
                    assignments.append(self._fee_assignment(existing))
                    continue

                assignment_id, charge_id = uuid4(), uuid4()
                connection.execute(
                    """INSERT INTO billing_charges
                    (id, tenant_id, student_id, description, amount, currency,
                     due_date, status, lifecycle_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', 'OPEN')""",
                    (str(charge_id), str(tenant_id), str(st_id), fee["name"],
                     fee["amount"], fee["currency"], fee["due_date"]),
                )
                snapshot_class_id = str(class_id) if fee["applicability"] == "CLASS" else None
                connection.execute("""INSERT INTO billing_fee_assignments
                    (id, tenant_id, fee_type_id, fee_type_version, student_id, academic_period_id,
                     charge_id, created_by, created_at, snapshot_name, snapshot_description,
                     snapshot_category, snapshot_applicability, amount, currency, snapshot_class_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (str(assignment_id), str(tenant_id), str(fee_type_id), fee["version"],
                     str(st_id), str(academic_period_id) if academic_period_id else None,
                     str(charge_id), str(actor_id), now.isoformat(), fee["name"],
                     fee["description"], fee["category"], fee["applicability"],
                     fee["amount"], fee["currency"], snapshot_class_id))
                assigned_count += 1
                row = connection.execute(
                    "SELECT * FROM billing_fee_assignments WHERE id = ?",
                    (str(assignment_id),),
                ).fetchone()
                assignments.append(self._fee_assignment(row))

            return ClassFeeAssignmentResult(
                fee_type_id=fee_type_id,
                class_id=class_id,
                academic_period_id=academic_period_id,
                total_eligible_students=total_eligible,
                assigned_count=assigned_count,
                already_assigned_count=already_assigned_count,
                assignments=tuple(assignments),
            )

    def record_payment(
        self,
        tenant_id: UUID,
        charge_id: UUID,
        money: Money,
        key: str,
        actor_id: UUID,
        actor_role: str = "ADMIN",
        payment_method: str = "CASH",
    ) -> Payment:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            charge_row = connection.execute(
                "SELECT * FROM billing_charges WHERE id = ? AND tenant_id = ?",
                (str(charge_id), str(tenant_id)),
            ).fetchone()
            if charge_row is None:
                raise LookupError("Frais introuvables dans cet etablissement.")
            if charge_row["currency"] != money.currency.value:
                raise ValueError("La devise du paiement ne correspond pas aux frais.")
            if payment_method != "CASH":
                raise ValueError("Le mode de paiement doit être espèces.")
            if connection.execute(
                """SELECT 1 FROM billing_fee_exemptions e
                   WHERE e.tenant_id = ? AND e.charge_id = ?
                     AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                     WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)""",
                (str(tenant_id), str(charge_id)),
            ).fetchone():
                raise ValueError("Cette obligation est exonérée et ne peut plus recevoir de paiement.")

            existing = connection.execute(
                """
                SELECT p.*,
                    CASE WHEN EXISTS (
                        SELECT 1 FROM billing_counter_entries e
                        WHERE e.tenant_id = p.tenant_id
                          AND e.original_payment_id = p.id
                    ) THEN 'CORRECTED'
                    ELSE COALESCE(p.lifecycle_status, p.status) END AS resolved_status
                FROM billing_payments p
                WHERE p.tenant_id = ? AND p.idempotency_key = ?
                """,
                (str(tenant_id), key),
            ).fetchone()
            if existing is not None:
                if (existing["charge_id"], existing["amount"], existing["currency"],
                    existing["payment_method"]) != (
                    str(charge_id), str(money.amount), money.currency.value, payment_method
                ):
                    raise ValueError("La cle d idempotence est deja utilisee avec une autre operation.")
                return self._payment(existing)

            charge_status = ChargeStatus(
                charge_row["lifecycle_status"]
                if "lifecycle_status" in charge_row.keys()
                else charge_row["status"]
            )
            if charge_status not in {
                ChargeStatus.OPEN,
                ChargeStatus.PARTIALLY_PAID,
            }:
                raise ValueError("Cette obligation ne peut plus recevoir de paiement.")

            paid = self._net_paid_by_charge(connection, tenant_id, (charge_id,))[str(charge_id)]
            remaining = Decimal(str(charge_row["amount"])) - paid
            if money.amount > remaining:
                raise ValueError("Le paiement depasse le solde restant.")

            payment_id = uuid4()
            recorded_at = datetime.now().astimezone()
            charge = Charge(
                UUID(charge_row["id"]),
                UUID(charge_row["tenant_id"]),
                UUID(charge_row["student_id"]),
                charge_row["description"],
                Money(Decimal(charge_row["amount"]), Currency(charge_row["currency"])),
                date.fromisoformat(charge_row["due_date"])
                if charge_row["due_date"]
                else None,
                charge_status,
            ).apply_payment(
                Money(Decimal(str(paid)) + money.amount, money.currency),
                actor_id,
                actor_role,
                occurred_at=recorded_at,
            )
            receipt_number = f"REC-{tenant_id.hex[:8]}-{payment_id.hex[:12]}"
            connection.execute(
                """INSERT INTO billing_payments
                (id, tenant_id, charge_id, student_id, amount, currency, idempotency_key, payment_method,
                 status, recorded_by, recorded_at, receipt_number)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?, ?, ?)""",
                (str(payment_id), str(tenant_id), charge_row["id"], charge_row["student_id"],
                 str(money.amount), money.currency.value, key, payment_method, str(actor_id),
                 recorded_at.isoformat(), receipt_number),
            )
            connection.execute(
                """INSERT INTO billing_receipts
                (number, tenant_id, payment_id, amount, currency, issued_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (receipt_number, str(tenant_id), str(payment_id), str(money.amount),
                 money.currency.value, recorded_at.isoformat()),
            )
            connection.execute(
                "UPDATE billing_charges SET lifecycle_status = ? "
                "WHERE tenant_id = ? AND id = ?",
                (charge.status.value, str(tenant_id), str(charge_id)),
            )
            if charge.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    charge.lifecycle_event,
                    connection,
                )
            SQLiteLifecycleAuditRepository.save_event(
                create_lifecycle_event(
                    aggregate_type="PAYMENT",
                    aggregate_id=payment_id,
                    tenant_id=tenant_id,
                    from_status="PENDING",
                    to_status="CONFIRMED",
                    actor_id=actor_id,
                    actor_role=actor_role,
                    allowed_roles=frozenset(
                        {"ADMIN", "DIRECTION", "ACCOUNTANT", "CASHIER"}
                    ),
                    occurred_at=recorded_at,
                ),
                connection,
            )
            row = connection.execute(
                "SELECT * FROM billing_payments WHERE id = ?", (str(payment_id),)
            ).fetchone()
        return self._payment(row)

    def summary(self, tenant_id: UUID, student_id: UUID) -> BillingSummary:
        with self._database.connect() as connection:
            charges = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND student_id = ? ORDER BY due_date, id",
                (str(tenant_id), str(student_id)),
            ).fetchall()
            payments = connection.execute(
                """SELECT p.*,
                    CASE WHEN EXISTS (
                        SELECT 1 FROM billing_counter_entries e
                        WHERE e.tenant_id = p.tenant_id
                          AND e.original_payment_id = p.id
                    ) THEN 'CORRECTED'
                    ELSE COALESCE(p.lifecycle_status, p.status) END AS resolved_status,
                    COALESCE(r.status, 'ISSUED') AS receipt_status
                FROM billing_payments p LEFT JOIN billing_receipts r
                ON r.tenant_id = p.tenant_id AND r.payment_id = p.id
                WHERE p.tenant_id = ? AND p.student_id = ? ORDER BY p.recorded_at, p.id""",
                (str(tenant_id), str(student_id)),
            ).fetchall()
            exemptions = connection.execute(
                """SELECT e.charge_id, e.amount FROM billing_fee_exemptions e
                   WHERE e.tenant_id = ?
                     AND e.charge_id IN (
                         SELECT c.id FROM billing_charges c
                         WHERE c.tenant_id = ? AND c.student_id = ?
                     )
                     AND NOT EXISTS (
                         SELECT 1 FROM billing_fee_exemption_reversals r
                         WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id
                     )""",
                (str(tenant_id), str(tenant_id), str(student_id)),
            ).fetchall()
        waived_by_charge = {
            UUID(row["charge_id"]): Decimal(str(row["amount"]))
            for row in exemptions
        }
        return BillingSummary(
            tuple(self._charge(row) for row in charges),
            tuple(self._payment(row) for row in payments),
            waived_by_charge,
        )

    def list_payments(
        self,
        tenant_id: UUID,
        *,
        student_id: UUID | None = None,
        class_id: UUID | None = None,
        status: str | None = None,
        recorded_from: date | None = None,
        recorded_to: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[tuple[Payment, ...], int]:
        student_param = str(student_id) if student_id is not None else None
        recorded_from_param = recorded_from.isoformat() if recorded_from is not None else None
        recorded_to_param = recorded_to.isoformat() if recorded_to is not None else None
        class_param = str(class_id) if class_id is not None else None
        where_params: tuple[object, ...] = (
            str(tenant_id),
            student_param,
            student_param,
            status,
            status,
            recorded_from_param,
            recorded_from_param,
            recorded_to_param,
            recorded_to_param,
            class_param,
            class_param,
        )
        with self._database.connect() as connection:
            total = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM billing_payments p
                WHERE p.tenant_id = ?
                  AND (? IS NULL OR p.student_id = ?)
                  AND (
                      ? IS NULL OR (
                          CASE WHEN EXISTS (
                              SELECT 1 FROM billing_counter_entries e
                              WHERE e.tenant_id = p.tenant_id
                                AND e.original_payment_id = p.id
                          ) THEN 'CORRECTED'
                          ELSE COALESCE(p.lifecycle_status, p.status) END
                      ) = ?
                  )
                  AND (? IS NULL OR date(p.recorded_at) >= date(?))
                  AND (? IS NULL OR date(p.recorded_at) <= date(?))
                  AND (
                      ? IS NULL OR EXISTS (
                          SELECT 1 FROM student_assignments sa
                          WHERE sa.tenant_id = p.tenant_id
                            AND sa.student_id = p.student_id
                            AND sa.academic_class_id = ?
                            AND sa.status = 'ACTIVE'
                      )
                  )
                """,
                where_params,
            ).fetchone()["total"]
            rows = connection.execute(
                """
                SELECT p.*,
                    CASE WHEN EXISTS (
                        SELECT 1 FROM billing_counter_entries e
                        WHERE e.tenant_id = p.tenant_id
                          AND e.original_payment_id = p.id
                    ) THEN 'CORRECTED'
                    ELSE COALESCE(p.lifecycle_status, p.status) END AS resolved_status,
                    COALESCE(r.status, 'ISSUED') AS receipt_status
                FROM billing_payments p
                LEFT JOIN billing_receipts r
                  ON r.tenant_id = p.tenant_id AND r.payment_id = p.id
                WHERE p.tenant_id = ?
                  AND (? IS NULL OR p.student_id = ?)
                  AND (
                      ? IS NULL OR (
                          CASE WHEN EXISTS (
                              SELECT 1 FROM billing_counter_entries e
                              WHERE e.tenant_id = p.tenant_id
                                AND e.original_payment_id = p.id
                          ) THEN 'CORRECTED'
                          ELSE COALESCE(p.lifecycle_status, p.status) END
                      ) = ?
                  )
                  AND (? IS NULL OR date(p.recorded_at) >= date(?))
                  AND (? IS NULL OR date(p.recorded_at) <= date(?))
                  AND (
                      ? IS NULL OR EXISTS (
                          SELECT 1 FROM student_assignments sa
                          WHERE sa.tenant_id = p.tenant_id
                            AND sa.student_id = p.student_id
                            AND sa.academic_class_id = ?
                            AND sa.status = 'ACTIVE'
                      )
                  )
                ORDER BY p.recorded_at DESC, p.id DESC
                LIMIT ? OFFSET ?
                """,
                (*where_params, limit, offset),
            ).fetchall()
        return tuple(self._payment(row) for row in rows), int(total)

    def list_arrears(
        self,
        tenant_id: UUID,
        *,
        student_id: UUID | None = None,
        class_id: UUID | None = None,
        as_of: date | None = None,
        overdue_only: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[tuple[ArrearItem, ...], int]:
        reference = as_of or date.today()
        student_param = str(student_id) if student_id is not None else None
        class_param = str(class_id) if class_id is not None else None
        params: tuple[object, ...] = (
            str(tenant_id),
            student_param,
            student_param,
            class_param,
            class_param,
        )
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    c.id AS charge_id,
                    c.student_id,
                    c.description,
                    c.currency,
                    c.amount AS amount_due,
                    c.due_date,
                    COALESCE(c.lifecycle_status, c.status) AS charge_status,
                    (
                        SELECT sa.academic_class_id
                        FROM student_assignments sa
                        WHERE sa.tenant_id = c.tenant_id
                          AND sa.student_id = c.student_id
                          AND sa.status = 'ACTIVE'
                        ORDER BY sa.updated_at DESC, sa.id DESC
                        LIMIT 1
                    ) AS class_id
                FROM billing_charges c
                WHERE c.tenant_id = ?
                  AND c.status = 'OPEN'
                  AND NOT EXISTS (
                      SELECT 1 FROM billing_fee_exemptions e
                      WHERE e.tenant_id = c.tenant_id AND e.charge_id = c.id
                        AND NOT EXISTS (
                            SELECT 1 FROM billing_fee_exemption_reversals r
                            WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id
                        )
                  )
                  AND (? IS NULL OR c.student_id = ?)
                  AND (
                      ? IS NULL OR EXISTS (
                          SELECT 1 FROM student_assignments sa
                          WHERE sa.tenant_id = c.tenant_id
                            AND sa.student_id = c.student_id
                            AND sa.academic_class_id = ?
                            AND sa.status = 'ACTIVE'
                      )
                  )
                ORDER BY c.due_date IS NULL, c.due_date, c.id
                """,
                params,
            ).fetchall()
            paid_by_charge = self._net_paid_by_charge(
                connection, tenant_id, (row["charge_id"] for row in rows),
            )

        items: list[ArrearItem] = []
        for row in rows:
            amount_due = Decimal(str(row["amount_due"])).quantize(Decimal("0.01"))
            amount_paid = paid_by_charge[row["charge_id"]].quantize(Decimal("0.01"))
            remaining = (amount_due - amount_paid).quantize(Decimal("0.01"))
            if remaining <= 0:
                continue
            due_date = (
                date.fromisoformat(row["due_date"]) if row["due_date"] else None
            )
            overdue = due_date is not None and due_date < reference
            if overdue_only and not overdue:
                continue
            items.append(
                ArrearItem(
                    charge_id=UUID(row["charge_id"]),
                    student_id=UUID(row["student_id"]),
                    description=row["description"],
                    currency=Currency(row["currency"]),
                    amount_due=amount_due,
                    amount_paid=amount_paid,
                    amount_remaining=remaining,
                    due_date=due_date,
                    charge_status=row["charge_status"],
                    overdue=overdue,
                    class_id=UUID(row["class_id"]) if row["class_id"] else None,
                )
            )

        total = len(items)
        page = tuple(items[offset : offset + limit])
        return page, total

    def reverse_payment(
        self,
        tenant_id: UUID,
        payment_id: UUID,
        reason: str,
        actor_id: UUID,
        actor_role: str = "ADMIN",
    ) -> CounterEntry:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            payment = connection.execute("SELECT * FROM billing_payments WHERE id = ? AND tenant_id = ?", (str(payment_id), str(tenant_id))).fetchone()
            if payment is None:
                raise LookupError("Paiement introuvable dans cet etablissement.")
            if payment["status"] != "CONFIRMED":
                raise ValueError("Seul un paiement confirme peut etre corrige.")
            if connection.execute("SELECT 1 FROM billing_counter_entries WHERE tenant_id = ? AND original_payment_id = ?", (str(tenant_id), str(payment_id))).fetchone() is not None:
                raise ValueError("Ce paiement a deja ete corrige.")
            if connection.execute(
                """SELECT 1 FROM billing_fee_exemptions e
                   JOIN billing_charges c ON c.tenant_id = e.tenant_id AND c.id = e.charge_id
                   WHERE e.tenant_id = ? AND c.id = ?
                     AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                     WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)""",
                (str(tenant_id), payment["charge_id"]),
            ).fetchone():
                raise ValueError("Révoquez d’abord l’exonération avant de corriger un paiement associé.")
            entry_id = uuid4()
            recorded_at = datetime.now().astimezone()
            connection.execute("""INSERT INTO billing_counter_entries
                (id, tenant_id, original_payment_id, amount, currency, reason, recorded_by, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (str(entry_id), str(tenant_id), str(payment_id), payment["amount"], payment["currency"], reason, str(actor_id), recorded_at.isoformat()))
            connection.execute("UPDATE billing_receipts SET status = 'REVERSED', reversed_by_entry_id = ? WHERE tenant_id = ? AND payment_id = ?", (str(entry_id), str(tenant_id), str(payment_id)))
            charge = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), payment["charge_id"]),
            ).fetchone()
            if charge is None:
                raise LookupError("Frais associes au paiement introuvables.")
            total_paid = self._net_paid_by_charge(
                connection, tenant_id, (UUID(charge["id"]),),
            )[charge["id"]]
            charge_status = (
                ChargeStatus.OPEN
                if total_paid == 0
                else ChargeStatus.SETTLED
                if total_paid >= Decimal(str(charge["amount"]))
                else ChargeStatus.PARTIALLY_PAID
            )
            previous_status = ChargeStatus(
                charge["lifecycle_status"]
                if "lifecycle_status" in charge.keys()
                else charge["status"]
            )
            if previous_status is not charge_status:
                connection.execute(
                    "UPDATE billing_charges SET lifecycle_status = ? "
                    "WHERE tenant_id = ? AND id = ?",
                    (charge_status.value, str(tenant_id), charge["id"]),
                )
                SQLiteLifecycleAuditRepository.save_event(
                    create_lifecycle_event(
                        aggregate_type="CHARGE",
                        aggregate_id=UUID(charge["id"]),
                        tenant_id=tenant_id,
                        from_status=previous_status.value,
                        to_status=charge_status.value,
                        actor_id=actor_id,
                        actor_role=actor_role,
                        allowed_roles=frozenset(
                            {"ADMIN", "DIRECTION", "ACCOUNTANT", "CASHIER"}
                        ),
                        reason=reason,
                        occurred_at=recorded_at,
                    ),
                    connection,
                )
            SQLiteLifecycleAuditRepository.save_event(
                create_lifecycle_event(
                    aggregate_type="PAYMENT",
                    aggregate_id=payment_id,
                    tenant_id=tenant_id,
                    from_status="CONFIRMED",
                    to_status="CORRECTED",
                    actor_id=actor_id,
                    actor_role=actor_role,
                    allowed_roles=frozenset(
                        {"ADMIN", "DIRECTION", "ACCOUNTANT"}
                    ),
                    reason=reason,
                    reason_required=True,
                    occurred_at=recorded_at,
                ),
                connection,
            )
        return CounterEntry(entry_id, tenant_id, payment_id, Money(Decimal(payment["amount"]), Currency(payment["currency"])), reason, actor_id, recorded_at)

    def grant_fee_exemption(
        self, tenant_id: UUID, charge_id: UUID, reason: str, actor_id: UUID
    ) -> dict:
        if not reason.strip():
            raise ValueError("Le motif d’exonération est obligatoire.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            charge = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
            if charge is None:
                raise LookupError("Frais introuvable dans cet établissement.")
            active = connection.execute(
                """SELECT 1 FROM billing_fee_exemptions e
                   WHERE e.tenant_id = ? AND e.charge_id = ?
                     AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                     WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)""",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
            if active:
                raise ValueError("Ce frais possède déjà une exonération active.")
            paid = self._net_paid_by_charge(connection, tenant_id, (charge_id,))[str(charge_id)]
            remaining = Decimal(str(charge["amount"])) - paid
            if remaining <= 0:
                raise ValueError("Un frais soldé ne nécessite pas d’exonération.")
            exemption_id = uuid4()
            granted_at = datetime.now().astimezone()
            connection.execute(
                """INSERT INTO billing_fee_exemptions
                   (id, tenant_id, charge_id, amount, reason, granted_by, granted_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (str(exemption_id), str(tenant_id), str(charge_id), str(remaining),
                 reason.strip(), str(actor_id), granted_at.isoformat()),
            )
            row = connection.execute(
                "SELECT * FROM billing_fee_exemptions WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(exemption_id)),
            ).fetchone()
        return dict(row)

    def reverse_fee_exemption(
        self, tenant_id: UUID, exemption_id: UUID, reason: str, actor_id: UUID
    ) -> dict:
        if not reason.strip():
            raise ValueError("Le motif de révocation est obligatoire.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            exemption = connection.execute(
                """SELECT e.* FROM billing_fee_exemptions e
                   WHERE e.tenant_id = ? AND e.id = ?
                     AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                     WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)""",
                (str(tenant_id), str(exemption_id)),
            ).fetchone()
            if exemption is None:
                raise LookupError("Exonération active introuvable dans cet établissement.")
            reversal_id = uuid4()
            reversed_at = datetime.now().astimezone()
            connection.execute(
                """INSERT INTO billing_fee_exemption_reversals
                   (id, tenant_id, exemption_id, reason, reversed_by, reversed_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(reversal_id), str(tenant_id), str(exemption_id), reason.strip(),
                 str(actor_id), reversed_at.isoformat()),
            )
            charge = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), exemption["charge_id"]),
            ).fetchone()
            paid = self._net_paid_by_charge(
                connection, tenant_id, (UUID(exemption["charge_id"]),)
            )[exemption["charge_id"]]
            target_status = (
                ChargeStatus.OPEN if paid == 0
                else ChargeStatus.SETTLED if paid >= Decimal(str(charge["amount"]))
                else ChargeStatus.PARTIALLY_PAID
            )
            previous_status = ChargeStatus(
                charge["lifecycle_status"]
                if "lifecycle_status" in charge.keys() else charge["status"]
            )
            if previous_status is not target_status:
                connection.execute(
                    "UPDATE billing_charges SET lifecycle_status = ? WHERE tenant_id = ? AND id = ?",
                    (target_status.value, str(tenant_id), charge["id"]),
                )
                SQLiteLifecycleAuditRepository.save_event(
                    create_lifecycle_event(
                        aggregate_type="CHARGE", aggregate_id=UUID(charge["id"]),
                        tenant_id=tenant_id, from_status=previous_status.value,
                        to_status=target_status.value, actor_id=actor_id,
                        actor_role="ADMIN", allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
                        reason=reason.strip(), occurred_at=reversed_at,
                    ),
                    connection,
                )
            row = connection.execute(
                "SELECT * FROM billing_fee_exemption_reversals WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(reversal_id)),
            ).fetchone()
        return dict(row)

    def list_finance_items(
        self,
        tenant_id: UUID,
        *,
        student_id: UUID | None = None,
        academic_year_id: UUID | None = None,
        academic_period_id: UUID | None = None,
        class_id: UUID | None = None,
        fee_type_id: UUID | None = None,
        currency: str | None = None,
        registration_number: str | None = None,
        status: str | None = None,
        limit: int = 10000,
    ) -> list[dict]:
        if currency is not None and currency not in {"USD", "CDF"}:
            raise ValueError("Devise invalide.")
        if status and status not in {"À payer", "Partiellement payé", "En ordre", "En retard", "Exonéré"}:
            raise ValueError("Filtre de statut financier invalide.")
        clauses = ["c.tenant_id = ?", "COALESCE(c.lifecycle_status, c.status) NOT IN ('CANCELLED', 'WRITTEN_OFF')"]
        params: list[object] = [str(tenant_id)]
        optional = (
            ("c.student_id = ?", str(student_id) if student_id else None),
            ("ay.id = ?", str(academic_year_id) if academic_year_id else None),
            ("p.id = ?", str(academic_period_id) if academic_period_id else None),
            ("COALESCE(fa.snapshot_class_id, sa.academic_class_id) = ?", str(class_id) if class_id else None),
            ("fa.fee_type_id = ?", str(fee_type_id) if fee_type_id else None),
            ("c.currency = ?", currency),
            ("LOWER(COALESCE(s.registration_number, '')) LIKE ?", f"%{registration_number.strip().lower()}%" if registration_number and registration_number.strip() else None),
        )
        for clause, value in optional:
            if value is not None:
                clauses.append(clause)
                params.append(value)
        query = f"""SELECT c.*, s.registration_number, s.first_name, s.last_name,
                    fa.id AS assignment_id, fa.fee_type_id, fa.academic_period_id,
                    COALESCE(fa.snapshot_name, c.description) AS fee_name,
                    COALESCE(fa.snapshot_class_id, sa.academic_class_id) AS report_class_id,
                    ac.name AS class_name, p.id AS report_period_id, p.name AS period_name,
                    ay.id AS report_year_id, ay.label AS academic_year_label,
                    EXISTS (SELECT 1 FROM billing_fee_exemptions e
                            WHERE e.tenant_id = c.tenant_id AND e.charge_id = c.id
                              AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                              WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)) AS is_exempt,
                    COALESCE((SELECT e.amount FROM billing_fee_exemptions e
                              WHERE e.tenant_id = c.tenant_id AND e.charge_id = c.id
                                AND NOT EXISTS (SELECT 1 FROM billing_fee_exemption_reversals r
                                                WHERE r.tenant_id = e.tenant_id AND r.exemption_id = e.id)
                              ORDER BY e.granted_at DESC LIMIT 1), '0.00') AS waived_amount
                 FROM billing_charges c
                 JOIN students s ON s.tenant_id = c.tenant_id AND s.id = c.student_id
                 LEFT JOIN billing_fee_assignments fa ON fa.tenant_id = c.tenant_id AND fa.charge_id = c.id
                 LEFT JOIN academic_periods p ON p.tenant_id = fa.tenant_id AND p.id = fa.academic_period_id
                 LEFT JOIN academic_years ay ON ay.tenant_id = p.tenant_id AND ay.id = p.academic_year_id
                 LEFT JOIN student_assignments sa ON sa.tenant_id = c.tenant_id AND sa.student_id = c.student_id
                      AND sa.academic_year_id = p.academic_year_id AND sa.status = 'ACTIVE'
                 LEFT JOIN academic_classes ac ON ac.tenant_id = c.tenant_id
                      AND ac.id = COALESCE(fa.snapshot_class_id, sa.academic_class_id)
                 WHERE {' AND '.join(clauses)}
                 ORDER BY COALESCE(ay.start_date, ''), COALESCE(p.start_date, ''),
                          s.last_name COLLATE NOCASE, s.first_name COLLATE NOCASE, c.id
                 LIMIT ?"""
        params.append(limit)
        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
            paid_by_charge = self._net_paid_by_charge(
                connection, tenant_id, (UUID(row["id"]) for row in rows)
            )
        results: list[dict] = []
        today = date.today()
        for row in rows:
            amount_due = Decimal(str(row["amount"]))
            amount_paid = paid_by_charge.get(row["id"], Decimal("0.00"))
            waived = Decimal(str(row["waived_amount"])) if row["is_exempt"] else Decimal("0.00")
            remaining = max(Decimal("0.00"), amount_due - amount_paid - waived)
            due_date = date.fromisoformat(row["due_date"]) if row["due_date"] else None
            if waived > 0:
                status_label = "Exonéré"
            elif remaining == 0:
                status_label = "En ordre"
            elif amount_paid > 0:
                status_label = "Partiellement payé"
            elif due_date and due_date < today:
                status_label = "En retard"
            else:
                status_label = "À payer"
            if status and status_label != status:
                continue
            results.append({
                "charge_id": row["id"], "student_id": row["student_id"],
                "registration_number": row["registration_number"],
                "student_name": f"{row['first_name']} {row['last_name']}".strip(),
                "fee_type_id": row["fee_type_id"], "fee_name": row["fee_name"],
                "academic_year_id": row["report_year_id"],
                "academic_year_label": row["academic_year_label"],
                "academic_period_id": row["report_period_id"],
                "period_name": row["period_name"],
                "class_id": row["report_class_id"], "class_name": row["class_name"],
                "currency": row["currency"], "amount_due": str(amount_due),
                "amount_paid": str(amount_paid), "amount_waived": str(waived),
                "amount_remaining": str(remaining), "due_date": due_date.isoformat() if due_date else None,
                "status": status_label,
            })
        return results

    def finance_report_filters(self, tenant_id: UUID) -> dict[str, list[dict]]:
        with self._database.connect() as connection:
            years = connection.execute(
                "SELECT id, label FROM academic_years WHERE tenant_id = ? ORDER BY start_date DESC, label",
                (str(tenant_id),),
            ).fetchall()
            periods = connection.execute(
                "SELECT id, name, academic_year_id FROM academic_periods WHERE tenant_id = ? ORDER BY start_date DESC, name",
                (str(tenant_id),),
            ).fetchall()
            classes = connection.execute(
                "SELECT id, name FROM academic_classes WHERE tenant_id = ? ORDER BY name COLLATE NOCASE",
                (str(tenant_id),),
            ).fetchall()
            fees = connection.execute(
                """SELECT id, name FROM billing_fee_types WHERE tenant_id = ?
                   AND COALESCE(lifecycle_status, status) != 'DRAFT'
                   ORDER BY name COLLATE NOCASE, version DESC""",
                (str(tenant_id),),
            ).fetchall()
        return {
            "years": [dict(row) for row in years],
            "periods": [dict(row) for row in periods],
            "classes": [dict(row) for row in classes],
            "fees": [dict(row) for row in fees],
        }

    def receipt_by_number(self, tenant_id: UUID, number: str):
        with self._database.connect() as connection:
            return connection.execute("""SELECT r.*, p.recorded_by, p.recorded_at,
                       p.payment_method, p.charge_id, p.student_id,
                       c.description AS charge_description,
                       s.first_name AS student_first_name,
                       s.last_name AS student_last_name,
                       s.registration_number
                FROM billing_receipts r
                JOIN billing_payments p
                  ON p.tenant_id = r.tenant_id AND p.id = r.payment_id
                JOIN billing_charges c
                  ON c.tenant_id = p.tenant_id AND c.id = p.charge_id
                JOIN students s
                  ON s.tenant_id = p.tenant_id AND s.id = p.student_id
                WHERE r.tenant_id = ? AND r.number = ?""",
                (str(tenant_id), number)).fetchone()

    @staticmethod
    def _fee_type(row):
        return FeeType(
            UUID(row["id"]),
            UUID(row["tenant_id"]),
            row["name"],
            row["description"],
            row["category"],
            Money(Decimal(row["amount"]), Currency(row["currency"])),
            UUID(row["academic_period_id"])
            if row["academic_period_id"]
            else None,
            UUID(row["target_class_id"]) if row["target_class_id"] else None,
            row["applicability"],
            row["lifecycle_status"]
            if "lifecycle_status" in row.keys()
            else row["status"],
            row["version"],
            UUID(row["created_by"]),
            datetime.fromisoformat(row["created_at"]),
            datetime.fromisoformat(row["updated_at"]),
            due_date=date.fromisoformat(row["due_date"]) if row["due_date"] else None,
        )

    @staticmethod
    def _fee_assignment(row):
        return FeeAssignment(UUID(row["id"]), UUID(row["tenant_id"]), UUID(row["fee_type_id"]), row["fee_type_version"], UUID(row["student_id"]), UUID(row["academic_period_id"]) if row["academic_period_id"] else None, UUID(row["snapshot_class_id"]) if row["snapshot_class_id"] else None, UUID(row["charge_id"]), Money(Decimal(row["amount"]), Currency(row["currency"])), UUID(row["created_by"]), datetime.fromisoformat(row["created_at"]))

    @staticmethod
    def _charge(row) -> Charge:
        return Charge(
            UUID(row["id"]),
            UUID(row["tenant_id"]),
            UUID(row["student_id"]),
            row["description"],
            Money(Decimal(row["amount"]), Currency(row["currency"])),
            date.fromisoformat(row["due_date"]) if row["due_date"] else None,
            row["lifecycle_status"]
            if "lifecycle_status" in row.keys()
            else row["status"],
        )

    @staticmethod
    def _payment(row) -> Payment:
        return Payment(
            UUID(row["id"]),
            UUID(row["tenant_id"]),
            UUID(row["charge_id"]),
            UUID(row["student_id"]),
            Money(Decimal(row["amount"]), Currency(row["currency"])),
            row["idempotency_key"],
            row["resolved_status"]
            if "resolved_status" in row.keys()
            else row["lifecycle_status"]
            if "lifecycle_status" in row.keys()
            else row["status"],
            UUID(row["recorded_by"]),
            datetime.fromisoformat(row["recorded_at"]),
            row["receipt_number"],
            row["receipt_status"] if "receipt_status" in row.keys() else "ISSUED",
            row["payment_method"] if "payment_method" in row.keys() else "UNSPECIFIED",
        )

    @staticmethod
    def _fee_reminder(row) -> FeeReminder:
        return FeeReminder(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            charge_id=UUID(row["charge_id"]),
            student_id=UUID(row["student_id"]),
            channel=row["channel"],
            recipient=row["recipient"],
            notes=row["notes"],
            sent_at=datetime.fromisoformat(row["sent_at"]),
            sent_by=UUID(row["sent_by"]),
        )

    def record_arrear_reminder(
        self,
        tenant_id: UUID,
        charge_id: UUID,
        channel: str,
        recipient: str,
        notes: str | None,
        actor_id: UUID,
    ) -> FeeReminder:
        now = datetime.now().astimezone()
        reminder_id = uuid4()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            charge = connection.execute(
                "SELECT * FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
            if charge is None:
                raise LookupError("Frais introuvable dans cet etablissement.")
            if charge["status"] != "OPEN":
                raise ValueError("Impossible d enregistrer une relance pour des frais annules.")

            amount_due = Decimal(str(charge["amount"])).quantize(Decimal("0.01"))
            amount_paid = self._net_paid_by_charge(connection, tenant_id, (charge_id,))[str(charge_id)]
            remaining = (amount_due - amount_paid).quantize(Decimal("0.01"))
            if remaining <= 0:
                raise ValueError("Ces frais ne presentent aucun arriere impaye.")

            connection.execute(
                """INSERT INTO billing_fee_reminders
                (id, tenant_id, charge_id, student_id, channel, recipient, notes, sent_at, sent_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(reminder_id),
                    str(tenant_id),
                    str(charge_id),
                    charge["student_id"],
                    channel,
                    recipient,
                    notes,
                    now.isoformat(),
                    str(actor_id),
                ),
            )
            row = connection.execute(
                "SELECT * FROM billing_fee_reminders WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(reminder_id)),
            ).fetchone()
        return self._fee_reminder(row)

    def list_arrear_reminders(self, tenant_id: UUID, charge_id: UUID) -> tuple[FeeReminder, ...]:
        with self._database.connect() as connection:
            charge = connection.execute(
                "SELECT 1 FROM billing_charges WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(charge_id)),
            ).fetchone()
            if charge is None:
                raise LookupError("Frais introuvable dans cet etablissement.")
            rows = connection.execute(
                """SELECT * FROM billing_fee_reminders
                WHERE tenant_id = ? AND charge_id = ?
                ORDER BY sent_at DESC, id DESC""",
                (str(tenant_id), str(charge_id)),
            ).fetchall()
        return tuple(self._fee_reminder(row) for row in rows)

