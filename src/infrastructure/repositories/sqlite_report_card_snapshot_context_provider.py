from src.academic.application.dto.report_card_snapshot_context import (
    ReportCardSnapshotContext,
)
from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.application.interfaces.academic_period_repository import (
    AcademicPeriodRepository,
)
from src.academic.application.interfaces.academic_year_repository import (
    AcademicYearRepository,
)
from src.academic.application.interfaces.enrollment_repository import (
    EnrollmentRepository,
)
from src.academic.application.interfaces.student_assignment_repository import (
    StudentAssignmentRepository,
)
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.interfaces.subject_repository import SubjectRepository
from src.academic.application.interfaces.report_card_snapshot_context_provider import (
    ReportCardSnapshotContextProvider,
)
from src.school.application.interfaces.school_profile_repository import (
    SchoolProfileRepository,
)
from src.academic.application.interfaces.academic_option_repository import (
    AcademicOptionRepository,
)


class SQLiteReportCardSnapshotContextProvider(ReportCardSnapshotContextProvider):
    """Resolve tenant-scoped identity and period labels for an immutable bulletin."""

    def __init__(
        self,
        students: StudentRepository,
        periods: AcademicPeriodRepository,
        years: AcademicYearRepository,
        enrollments: EnrollmentRepository,
        assignments: StudentAssignmentRepository,
        classes: AcademicClassRepository,
        options: AcademicOptionRepository,
        subjects: SubjectRepository,
        school_profiles: SchoolProfileRepository,
    ) -> None:
        self._students = students
        self._periods = periods
        self._years = years
        self._enrollments = enrollments
        self._assignments = assignments
        self._classes = classes
        self._options = options
        self._subjects = subjects
        self._school_profiles = school_profiles

    def build(self, tenant_id, student_id, academic_period_id, subject_ids):
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise ValueError("Élève introuvable pour préparer le bulletin.")
        period = self._periods.find_by_id(academic_period_id, tenant_id)
        if period is None:
            raise ValueError("Période introuvable pour préparer le bulletin.")

        year = (
            self._years.find_by_id(period.academic_year_id, tenant_id)
            if period.academic_year_id is not None
            else None
        )
        class_name = ""
        option_name = ""
        class_resolution = "UNAVAILABLE"
        if period.academic_year_id is not None:
            overlapping_enrollments = [
                enrollment
                for enrollment in self._enrollments.find_by_student(student_id, tenant_id)
                if enrollment.academic_year_id == period.academic_year_id
                and enrollment.enrollment_date <= period.end_date
                and (enrollment.end_date is None or enrollment.end_date >= period.start_date)
            ]
            if len(overlapping_enrollments) == 1:
                enrollment = overlapping_enrollments[0]
                academic_class = self._classes.find_by_id(
                    enrollment.academic_class_id, tenant_id
                )
                if academic_class is not None:
                    class_name = academic_class.name
                    class_resolution = "RESOLVED"
                matching_assignments = [
                    assignment
                    for assignment in self._assignments.list_by_student(student_id, tenant_id)
                    if assignment.academic_year_id == period.academic_year_id
                    and assignment.academic_class_id == enrollment.academic_class_id
                    and assignment.created_at.date() <= period.end_date
                    and (assignment.closed_at is None or assignment.closed_at.date() >= period.start_date)
                ]
                if len(matching_assignments) == 1:
                    option_id = matching_assignments[0].academic_option_id
                    option = self._options.find_by_id(option_id, tenant_id) if option_id else None
                    option_name = option.name if option is not None else ""
            elif len(overlapping_enrollments) > 1:
                class_resolution = "AMBIGUOUS"

        details = student.personal_details
        full_name = " ".join(
            item for item in (student.first_name, details.post_name, student.last_name) if item
        )
        profile = self._school_profiles.find_by_tenant(tenant_id)
        subjects = self._subjects.find_many_by_ids(subject_ids, tenant_id)
        return ReportCardSnapshotContext(
            school={
                "tenant_id": str(tenant_id),
                "display_name": profile.display_name if profile else "",
                "legal_name": profile.legal_name if profile else "",
                "address": profile.address if profile else None,
                "logo_url": profile.logo_url if profile else None,
            },
            student={
                "id": str(student.id),
                "first_name": student.first_name,
                "last_name": student.last_name,
                "post_name": details.post_name or "",
                "full_name": full_name,
                "registration_number": student.registration_number or "",
                "permanent_number": student.registration_number or "",
                "birth_date": details.birth_date.isoformat() if details.birth_date else "",
                "birth_place": details.birth_place or "",
                "class_name": class_name or ("À CONFIRMER" if class_resolution == "AMBIGUOUS" else ""),
                "option_name": option_name,
                "class_resolution": class_resolution,
            },
            academic={
                "period_id": str(period.id),
                "period_name": period.name,
                "year_id": str(year.id) if year else "",
                "year_label": year.label if year else "",
            },
            subject_names={str(subject_id): subjects[subject_id].name for subject_id in subject_ids if subject_id in subjects},
        )
