from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class ReportCardAIFeedback:
    report_card_id: UUID
    student_name: str
    encouraging: str
    analytical: str
    demanding: str


@dataclass(frozen=True)
class EarlyWarningAIDiagnosis:
    student_id: UUID
    student_name: str
    academic_period_id: UUID
    risk_level: str
    risk_score: int
    diagnostic_summary: str
    root_causes: list[str]
    action_plan: list[str]


@dataclass(frozen=True)
class ParentPortalAISummary:
    student_id: UUID
    report_card_id: UUID
    period_name: str
    headline: str
    summary: str
    tips_for_home: list[str]
