from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from src.academic.application.dto.ai_pedagogical import (
    EarlyWarningAIDiagnosis,
    ParentPortalAISummary,
    ReportCardAIFeedback,
)
from src.academic.application.use_cases.generate_report_card_ai_feedback import (
    GenerateReportCardAIFeedback,
)
from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.deliberation import Deliberation, DeliberationDecision
from src.academic.domain.entities.report_card import ReportCard, ReportCardStatus
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.subject import Subject
from src.infrastructure.ai.pedagogical_ai_service import EduNovaAIPedagogicalService
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_academic_period_repository import (
    SQLiteAcademicPeriodRepository,
)
from src.infrastructure.repositories.sqlite_deliberation_repository import (
    SQLiteDeliberationRepository,
)
from src.infrastructure.repositories.sqlite_report_card_repository import (
    SQLiteReportCardRepository,
)
from src.infrastructure.repositories.sqlite_student_repository import (
    SQLiteStudentRepository,
)
from src.infrastructure.repositories.sqlite_subject_repository import (
    SQLiteSubjectRepository,
)
from src.tenancy.domain.entities.tenant import Tenant
from src.tenancy.infrastructure.repositories.sqlite_tenant_repository import (
    SQLiteTenantRepository,
)


def test_generate_report_card_ai_feedback_returns_typed_dto_with_uuid():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    tenant_id = uuid4()
    SQLiteTenantRepository(database).save(
        Tenant(id=tenant_id, name="Lycee Test", slug=f"lycee-{tenant_id.hex[:6]}", active=True)
    )
    student = Student(id=uuid4(), tenant_id=tenant_id, first_name="Kofi", last_name="Banza")
    SQLiteStudentRepository(database).save(student)
    subject = Subject(id=uuid4(), tenant_id=tenant_id, name="Physique", code="PHY-1", coefficient=3.0)
    SQLiteSubjectRepository(database).save(subject)
    period = AcademicPeriod(
        id=uuid4(),
        tenant_id=tenant_id,
        name="Trimestre 1",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 20),
    )
    SQLiteAcademicPeriodRepository(database).save(period)
    deliberation = SQLiteDeliberationRepository(database).save(
        Deliberation(
            student_id=student.id,
            average=14.0,
            failed_subjects=0,
            decision=DeliberationDecision.ADMITTED,
            tenant_id=tenant_id,
            academic_period_id=period.id,
            record_version=1,
            id=uuid4(),
            status="VALIDATED",
            version=1,
            created_by=uuid4(),
            created_at=datetime.now(timezone.utc),
            validated_by=uuid4(),
            validated_at=datetime.now(timezone.utc),
        )
    )
    snapshot = {
        "general_average": 14.0,
        "subject_results": [{"subject_id": str(subject.id), "average": 14.0, "coefficient": 3.0}],
        "deliberation": {"decision": "ADMITTED"},
    }
    report_card = ReportCard(
        id=uuid4(),
        tenant_id=tenant_id,
        student_id=student.id,
        academic_period_id=period.id,
        deliberation_id=deliberation.id,
        deliberation_version=1,
        record_version=1,
        report_version=1,
        status=ReportCardStatus.ISSUED,
        snapshot=snapshot,
        snapshot_hash=ReportCard.calculate_snapshot_hash(snapshot),
        created_at=datetime.now(timezone.utc),
        issued_at=datetime.now(timezone.utc),
        issued_by=uuid4(),
    )
    SQLiteReportCardRepository(database).save(report_card)

    use_case = GenerateReportCardAIFeedback(
        ai_service=EduNovaAIPedagogicalService(api_key=None),
        report_cards=SQLiteReportCardRepository(database),
        students=SQLiteStudentRepository(database),
        subjects=SQLiteSubjectRepository(database),
    )
    result = use_case.execute(tenant_id, report_card.id)

    assert isinstance(result, ReportCardAIFeedback)
    assert isinstance(result.report_card_id, UUID)
    assert result.report_card_id == report_card.id
    assert result.student_name == "Kofi Banza"
    assert EarlyWarningAIDiagnosis.__dataclass_fields__["student_id"].type is UUID
    assert ParentPortalAISummary.__dataclass_fields__["report_card_id"].type is UUID
