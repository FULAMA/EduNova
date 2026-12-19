from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.academic.application.use_cases.get_direction_dashboard import GetDirectionDashboard


class SQLiteDirectionCopilotRepository:
    def __init__(self, database):
        self._database = database
        self._dashboard = GetDirectionDashboard(database)

    def get_metrics(self, tenant_id: UUID) -> dict:
        now = datetime.now(timezone.utc)
        today = now.date().isoformat()
        cutoff = (now.date() - timedelta(days=30)).isoformat()
        dashboard = self._dashboard.execute(tenant_id)
        financial = {
            "expected": {item.currency: str(item.amount) for item in dashboard.expected_amounts},
            "collected": {item.currency: str(item.amount) for item in dashboard.paid_amounts},
            "outstanding": {item.currency: str(item.amount) for item in dashboard.remaining_amounts},
            "recovery_rate_percent": {
                item.currency: str(item.rate_percent) if item.rate_percent is not None else None
                for item in dashboard.recovery_rates
            },
        }
        with self._database.connect() as conn:
            enrollment = conn.execute(
                """SELECT
                     SUM(CASE WHEN status='ACTIVE' THEN 1 ELSE 0 END) AS active,
                     SUM(CASE WHEN enrollment_date>=? THEN 1 ELSE 0 END) AS recent_30d,
                     COUNT(*) AS total
                   FROM enrollments WHERE tenant_id=?""",
                (cutoff, str(tenant_id)),
            ).fetchone()
            staff_roles = conn.execute(
                """SELECT role, COUNT(*) AS total FROM memberships
                   WHERE tenant_id=? AND active=1 AND lifecycle_status='ACTIVE' AND role IN ('ADMIN','DIRECTION','PROF','TEACHER','ACCOUNTANT','CASHIER')
                   GROUP BY role ORDER BY role""",
                (str(tenant_id),),
            ).fetchall()
            staff = conn.execute(
                """SELECT
                     COUNT(*) AS profiles,
                     SUM(CASE WHEN employment_status='ACTIVE' THEN 1 ELSE 0 END) AS active_profiles
                   FROM staff_profiles WHERE tenant_id=?""",
                (str(tenant_id),),
            ).fetchone()
            leave = conn.execute(
                "SELECT COUNT(*) AS pending FROM staff_leave_requests WHERE tenant_id=? AND status='PENDING'",
                (str(tenant_id),),
            ).fetchone()
            invitations = conn.execute(
                """SELECT
                     SUM(CASE WHEN status='PENDING' AND expires_at>? THEN 1 ELSE 0 END) AS pending,
                     SUM(CASE WHEN status='PENDING' AND expires_at<=? THEN 1 ELSE 0 END) AS expired_pending
                   FROM staff_invitations WHERE tenant_id=?""",
                (now.isoformat(), now.isoformat(), str(tenant_id)),
            ).fetchone()
            documents = conn.execute(
                """SELECT
                     SUM(CASE WHEN status='PENDING' THEN 1 ELSE 0 END) AS pending,
                     SUM(CASE WHEN status='APPROVED' THEN 1 ELSE 0 END) AS approved
                   FROM school_document_requests WHERE tenant_id=?""",
                (str(tenant_id),),
            ).fetchone()
            active_assignments = conn.execute(
                "SELECT COUNT(*) AS total FROM student_assignments WHERE tenant_id=? AND status='ACTIVE'",
                (str(tenant_id),),
            ).fetchone()
            overdue = conn.execute(
                """WITH paid AS (
                     SELECT tenant_id,charge_id,SUM(CAST(amount AS DECIMAL)) AS total
                     FROM billing_payments WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED'
                     GROUP BY tenant_id,charge_id
                   ), reversed AS (
                     SELECT p.tenant_id,p.charge_id,SUM(CAST(e.amount AS DECIMAL)) AS total
                     FROM billing_counter_entries e
                     JOIN billing_payments p ON p.tenant_id=e.tenant_id AND p.id=e.original_payment_id
                     WHERE e.tenant_id=? GROUP BY p.tenant_id,p.charge_id
                   )
                   SELECT c.currency, COUNT(*) AS charges,
                     SUM(CASE WHEN CAST(c.amount AS DECIMAL)-COALESCE(p.total,0)+COALESCE(r.total,0)>0
                              THEN CAST(c.amount AS DECIMAL)-COALESCE(p.total,0)+COALESCE(r.total,0) ELSE 0 END) AS outstanding
                   FROM billing_charges c
                   LEFT JOIN paid p ON p.tenant_id=c.tenant_id AND p.charge_id=c.id
                   LEFT JOIN reversed r ON r.tenant_id=c.tenant_id AND r.charge_id=c.id
                   WHERE c.tenant_id=? AND c.lifecycle_status IN ('OPEN','PARTIALLY_PAID') AND c.due_date<?
                     AND CAST(c.amount AS DECIMAL)-COALESCE(p.total,0)+COALESCE(r.total,0)>0
                   GROUP BY c.currency ORDER BY c.currency""",
                (str(tenant_id), str(tenant_id), str(tenant_id), today),
            ).fetchall()
            anomalies = conn.execute(
                """WITH paid AS (
                     SELECT tenant_id,charge_id,SUM(CAST(amount AS DECIMAL)) AS total
                     FROM billing_payments WHERE tenant_id=? AND status='CONFIRMED' AND lifecycle_status='CONFIRMED'
                     GROUP BY tenant_id,charge_id
                   ), reversed AS (
                     SELECT p.tenant_id,p.charge_id,SUM(CAST(e.amount AS DECIMAL)) AS total
                     FROM billing_counter_entries e
                     JOIN billing_payments p ON p.tenant_id=e.tenant_id AND p.id=e.original_payment_id
                     WHERE e.tenant_id=? GROUP BY p.tenant_id,p.charge_id
                   )
                   SELECT COUNT(*) AS overpaid FROM billing_charges c
                   LEFT JOIN paid p ON p.tenant_id=c.tenant_id AND p.charge_id=c.id
                   LEFT JOIN reversed r ON r.tenant_id=c.tenant_id AND r.charge_id=c.id
                   WHERE c.tenant_id=? AND c.lifecycle_status NOT IN ('CANCELLED','WRITTEN_OFF')
                     AND CAST(c.amount AS DECIMAL)-COALESCE(p.total,0)+COALESCE(r.total,0)<0""",
                (str(tenant_id), str(tenant_id), str(tenant_id)),
            ).fetchone()

        return {
            "active_students": int(dashboard.active_students),
            "active_enrollments": int(enrollment["active"] or 0),
            "enrollments_last_30_days": int(enrollment["recent_30d"] or 0),
            "enrollments_total": int(enrollment["total"] or 0),
            "active_class_assignments": int(active_assignments["total"] or 0),
            "staff_memberships_by_role": {str(row["role"]): int(row["total"]) for row in staff_roles},
            "staff_profiles_total": int(staff["profiles"] or 0),
            "staff_profiles_active": int(staff["active_profiles"] or 0),
            "pending_leave_requests": int(leave["pending"] or 0),
            "pending_invitations": int(invitations["pending"] or 0),
            "expired_pending_invitations": int(invitations["expired_pending"] or 0),
            "pending_document_requests": int(documents["pending"] or 0),
            "approved_document_requests_waiting_issue": int(documents["approved"] or 0),
            "financial": financial,
            "overdue_charges_by_currency": {
                str(row["currency"]): {"charge_count": int(row["charges"]), "outstanding": str(row["outstanding"] or 0)}
                for row in overdue
            },
            "overpaid_open_charges_count": int(anomalies["overpaid"] or 0),
            "as_of": now.isoformat(),
        }
