from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Callable, Protocol, Sequence
from uuid import UUID

from src.intelligence_platform.application.orchestrator import IntelligenceOrchestrator
from src.intelligence_platform.application.tool_registry import ToolRegistry
from src.intelligence_platform.domain.contracts import (
    ActorContext,
    DataClassification,
    ToolDefinition,
    ToolInvocation,
)


class _HeadcountItem(Protocol):
    class_name: str
    active_students: int


class _CurrencyAmountItem(Protocol):
    currency: str
    amount: Decimal


class _RecoveryRateItem(Protocol):
    currency: str
    rate_percent: Decimal | None


class _DirectionDashboardData(Protocol):
    active_students: int | None
    headcount_by_class: Sequence[_HeadcountItem]
    expected_amounts: Sequence[_CurrencyAmountItem]
    paid_amounts: Sequence[_CurrencyAmountItem]
    remaining_amounts: Sequence[_CurrencyAmountItem]
    recovery_rates: Sequence[_RecoveryRateItem]


def _as_mapping(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return 0
    return 0


def _as_float(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


class ReadOnlyBusinessTools:
    """Allowlisted, tenant-scoped read-only facade over business repositories/use cases."""

    def __init__(
        self,
        dashboard_provider: Callable[[UUID], _DirectionDashboardData],
        hr_summary_provider: Callable[[UUID], dict[str, object]] | None = None,
        secretariat_summary_provider: Callable[[UUID], dict[str, object]] | None = None,
        attendance_summary_provider: Callable[[UUID], dict[str, object]] | None = None,
    ):
        self._dashboard_provider = dashboard_provider
        self._summary_providers = {
            "school.hr.summary.read": hr_summary_provider,
            "school.secretariat.queue.read": secretariat_summary_provider,
            "school.attendance.summary.read": attendance_summary_provider,
        }
        self._registry = ToolRegistry()
        definitions = (
            ("school.overview.read", "direction.dashboard.read", DataClassification.INTERNAL),
            ("school.finance.summary.read", "finance.analytics.read", DataClassification.CONFIDENTIAL),
            ("school.hr.summary.read", "hr.directory.read", DataClassification.CONFIDENTIAL),
            ("school.secretariat.queue.read", "secretariat.queue.read", DataClassification.CONFIDENTIAL),
            ("school.attendance.summary.read", "direction.dashboard.read", DataClassification.CONFIDENTIAL),
            ("school.direction.alerts.read", "direction.alerts.read", DataClassification.CONFIDENTIAL),
        )
        for name, permission, classification in definitions:
            self._registry.register(ToolDefinition(
                name=name,
                required_permission=permission,
                mutating=False,
                minimum_classification=classification,
            ))
        self._orchestrator = IntelligenceOrchestrator(self._registry)

    def catalog(self, actor: ActorContext) -> list[dict[str, str]]:
        descriptions = {
            "school.overview.read": ("Vue agrégée des effectifs et classes", "direction.dashboard.read"),
            "school.finance.summary.read": ("Synthèse financière agrégée", "finance.analytics.read"),
            "school.hr.summary.read": ("Indicateurs RH agrégés, sans dossiers nominatifs", "hr.directory.read"),
            "school.secretariat.queue.read": ("État agrégé de la file du secrétariat", "secretariat.queue.read"),
            "school.attendance.summary.read": ("Statistiques agrégées de présence et d'absence", "direction.dashboard.read"),
            "school.direction.alerts.read": ("Signaux de vigilance transversaux pour la direction", "direction.alerts.read"),
        }
        return [
            {"name": name, "description": description, "permission": permission, "mode": "READ_ONLY"}
            for name, (description, permission) in descriptions.items()
            if permission in actor.permissions and (
                name not in self._summary_providers or self._summary_providers[name] is not None
            )
        ]

    def execute(self, actor: ActorContext, name: str, arguments: dict[str, object] | None = None) -> dict[str, object]:
        supplied = arguments or {}
        if supplied:
            raise ValueError("Cet outil n'accepte aucun argument client.")
        definition = self._registry.get(name)
        if definition is None:
            raise LookupError("Outil introuvable.")
        invocation = ToolInvocation(name=name, tenant_uid=actor.tenant_uid, arguments={})
        decision = self._orchestrator.authorize_tool(actor, invocation)
        if not decision.allowed:
            raise PermissionError("Accès à cet outil refusé.")

        if name == "school.direction.alerts.read":
            payload = self._direction_alerts(actor)
            source = "intelligence_platform.aggregate_direction_signals"
        elif name in self._summary_providers:
            provider = self._summary_providers[name]
            if provider is None:
                raise LookupError("Cette source métier n'est pas disponible.")
            payload = provider(actor.tenant_uid)
            source = {
                "school.hr.summary.read": "infrastructure.repositories.SQLiteStaffHRRepository.intelligence_summary",
                "school.secretariat.queue.read": "infrastructure.repositories.SQLiteSecretariatWorkflowRepository.intelligence_summary",
                "school.attendance.summary.read": "infrastructure.repositories.SQLiteAttendanceRepository.intelligence_summary",
            }[name]
        else:
            dashboard = self._dashboard_provider(actor.tenant_uid)
            if name == "school.overview.read":
                payload = {
                    "active_students": dashboard.active_students,
                    "headcount_by_class": [
                        {"class_name": item.class_name, "active_students": item.active_students}
                        for item in dashboard.headcount_by_class
                    ],
                }
            elif name == "school.finance.summary.read":
                payload = {
                    "expected_amounts": [
                        {"currency": item.currency, "amount": str(item.amount)}
                        for item in dashboard.expected_amounts
                    ],
                    "paid_amounts": [
                        {"currency": item.currency, "amount": str(item.amount)}
                        for item in dashboard.paid_amounts
                    ],
                    "remaining_amounts": [
                        {"currency": item.currency, "amount": str(item.amount)}
                        for item in dashboard.remaining_amounts
                    ],
                    "recovery_rates": [
                        {"currency": item.currency, "rate_percent": str(item.rate_percent) if item.rate_percent is not None else None}
                        for item in dashboard.recovery_rates
                    ],
                }
            else:
                raise LookupError("Outil introuvable.")
            source = "academic.application.GetDirectionDashboard"

        return {
            "tool": name,
            "mode": "READ_ONLY",
            "tenant_uid": str(actor.tenant_uid),
            "correlation_id": actor.correlation_id,
            "source": source,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data": payload,
        }

    def _direction_alerts(self, actor: ActorContext) -> dict[str, object]:
        """Produce explainable signals only from modules the actor may read."""
        signals: list[dict[str, str]] = []
        tenant_uid = actor.tenant_uid
        attendance_provider = self._summary_providers.get("school.attendance.summary.read")
        secretariat_provider = self._summary_providers.get("school.secretariat.queue.read")
        hr_provider = self._summary_providers.get("school.hr.summary.read")

        if attendance_provider is not None and "direction.dashboard.read" in actor.permissions:
            attendance = attendance_provider(tenant_uid)
            recent = _as_mapping(attendance.get("last_30_days"))
            rate_value = recent.get("attendance_rate_percent")
            rate = _as_float(rate_value)
            sessions = _as_int(recent.get("total_sessions", 0))
            if rate is not None and sessions >= 20 and rate < 90:
                signals.append({
                    "code": "ATTENDANCE_RATE_LOW",
                    "severity": "WARNING",
                    "message": "Le taux de présence agrégé des 30 derniers jours est inférieur à 90 %.",
                    "evidence": f"{rate_value}% sur {sessions} relevés",
                })

        if secretariat_provider is not None and "secretariat.queue.read" in actor.permissions:
            secretariat = secretariat_provider(tenant_uid)
            overdue = _as_int(secretariat.get("overdue_open_items", 0))
            unassigned = _as_int(secretariat.get("requests_awaiting_assignment", 0))
            if overdue:
                signals.append({
                    "code": "SECRETARIAT_OVERDUE",
                    "severity": "WARNING",
                    "message": "Des dossiers du secrétariat ont dépassé leur échéance.",
                    "evidence": f"{overdue} dossier(s) en retard",
                })
            if unassigned:
                signals.append({
                    "code": "SECRETARIAT_UNASSIGNED",
                    "severity": "INFO",
                    "message": "Des demandes administratives attendent une affectation.",
                    "evidence": f"{unassigned} demande(s) non affectée(s)",
                })

        if hr_provider is not None and "hr.directory.read" in actor.permissions:
            hr = hr_provider(tenant_uid)
            pending_by_status = _as_mapping(hr.get("leave_requests_by_status"))
            pending = _as_int(pending_by_status.get("PENDING", 0))
            if pending:
                signals.append({
                    "code": "HR_LEAVE_PENDING",
                    "severity": "INFO",
                    "message": "Des demandes de congé attendent une revue.",
                    "evidence": f"{pending} demande(s) en attente",
                })

        dashboard = (
            self._dashboard_provider(tenant_uid)
            if "finance.analytics.read" in actor.permissions
            else None
        )
        outstanding = [
            {"currency": item.currency, "amount": str(item.amount)}
            for item in (dashboard.remaining_amounts if dashboard is not None else ())
            if item.amount > 0
        ]
        if outstanding:
            signals.append({
                "code": "FINANCE_OUTSTANDING_BALANCE",
                "severity": "INFO",
                "message": "Des soldes scolaires restent à recouvrer.",
                "evidence": "; ".join(f"{item['amount']} {item['currency']}" for item in outstanding),
            })

        return {
            "signals": signals,
            "signal_count": len(signals),
            "notice": "Signaux indicatifs calculés à partir d'agrégats ; aucune action automatique n'est déclenchée.",
        }
