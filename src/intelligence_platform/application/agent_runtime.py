from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Callable
from uuid import uuid4

from src.intelligence_platform.domain.contracts import ActorContext


READ_ONLY_TOOL_ORDER = (
    "school.overview.read",
    "school.finance.summary.read",
    "school.hr.summary.read",
    "school.secretariat.queue.read",
    "school.attendance.summary.read",
    "school.direction.alerts.read",
)


@dataclass(frozen=True, slots=True)
class AgentStep:
    tool_name: str
    mode: str = "READ_ONLY"


@dataclass(frozen=True, slots=True)
class AgentPlan:
    plan_id: str
    intent: str
    steps: tuple[AgentStep, ...]
    requires_human_confirmation: bool = False


@dataclass(frozen=True, slots=True)
class AgentStepResult:
    tool_name: str
    status: str
    result: dict[str, object] | None = None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class AgentExecution:
    plan_id: str
    status: str
    results: tuple[AgentStepResult, ...]


class AgentRuntime:
    """
    First deterministic agent runtime.

    Planning is rule-based and bounded. It can execute only the fixed read-only
    business tool allowlist; it cannot generate code, URLs, SQL or mutations.
    Each tool still enforces the actor's permission and tenant scope.
    """

    MAX_STEPS = 6
    FULL_REPORT_TERMS = (
        "bilan complet",
        "rapport complet",
        "rapport de direction",
        "diagnostic complet",
        "etat complet",
        "pilotage global",
        "vue globale",
    )
    TOOL_TERMS = {
        "school.finance.summary.read": (
            "finance", "encaissement", "recouvrement", "paiement",
            "frais scolaires", "recettes", "impayes",
        ),
        "school.direction.alerts.read": (
            "alerte", "alertes", "vigilance", "risques de direction",
            "points critiques",
        ),
        "school.attendance.summary.read": (
            "presence", "presences", "absences", "absenteisme",
            "assiduite", "taux de presence",
        ),
        "school.hr.summary.read": (
            "rh", "ressources humaines", "personnel", "employes",
            "effectif du personnel", "conges", "contrats", "recrutement",
        ),
        "school.secretariat.queue.read": (
            "secretariat", "dossiers administratifs", "demandes de documents",
            "file d'attente", "dossiers en retard", "documents en attente",
        ),
        "school.overview.read": (
            "effectif", "inscription", "inscrits", "eleves", "classes",
            "scolarise",
        ),
    }

    @staticmethod
    def _normalize(message: str) -> str:
        normalized = unicodedata.normalize("NFKD", message.casefold())
        return "".join(char for char in normalized if not unicodedata.combining(char))

    def plan(self, message: str) -> AgentPlan:
        if not message or not message.strip() or len(message) > 20000:
            raise ValueError("La demande de l'agent est vide ou trop volumineuse.")
        normalized = self._normalize(message)
        selected: tuple[str, ...]
        if any(term in normalized for term in self.FULL_REPORT_TERMS):
            selected = READ_ONLY_TOOL_ORDER
            intent = "SCHOOL_FULL_OVERVIEW"
        else:
            selected = tuple(
                name for name in READ_ONLY_TOOL_ORDER
                if any(term in normalized for term in self.TOOL_TERMS.get(name, ()))
            )
            intent = "SCHOOL_READ_ONLY_ANALYSIS" if selected else "GENERAL_ASSISTANCE"
        steps = tuple(AgentStep(name) for name in selected[: self.MAX_STEPS])
        return AgentPlan(
            plan_id=str(uuid4()),
            intent=intent,
            steps=steps,
            requires_human_confirmation=False,
        )

    def execute_read_only(
        self,
        actor: ActorContext,
        plan: AgentPlan,
        executor: Callable[[ActorContext, str], dict[str, object]],
    ) -> AgentExecution:
        if len(plan.steps) > self.MAX_STEPS:
            raise ValueError("Le plan dépasse le nombre maximal d'étapes autorisées.")
        if any(step.mode != "READ_ONLY" or step.tool_name not in READ_ONLY_TOOL_ORDER for step in plan.steps):
            raise PermissionError("Le plan contient une opération non autorisée.")
        results: list[AgentStepResult] = []
        for step in plan.steps:
            try:
                result = executor(actor, step.tool_name)
                results.append(AgentStepResult(step.tool_name, "SUCCESS", result=result))
            except PermissionError:
                results.append(AgentStepResult(step.tool_name, "DENIED", reason="Permission insuffisante."))
            except LookupError:
                results.append(AgentStepResult(step.tool_name, "UNAVAILABLE", reason="Source métier indisponible."))
            except ValueError:
                results.append(AgentStepResult(step.tool_name, "INVALID", reason="Requête invalide."))
        if not results:
            status = "NO_ACTION"
        elif all(item.status == "SUCCESS" for item in results):
            status = "COMPLETED"
        elif any(item.status == "SUCCESS" for item in results):
            status = "PARTIAL"
        else:
            status = "BLOCKED"
        return AgentExecution(plan.plan_id, status, tuple(results))
