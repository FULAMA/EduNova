from uuid import UUID

from src.academic.domain.entities.student_academic_record import (
    AcademicRecordStatus,
    StudentAcademicRecord,
)
from src.academic.domain.value_objects.subject_result import SubjectResult


class StudentAcademicRecordMapper:

    @staticmethod
    def to_dict(record: StudentAcademicRecord) -> dict:
        return {
            "tenant_id": str(record.tenant_id),
            "student_id": str(record.student_id),
            "academic_period_id": str(record.academic_period_id),
            "subject_results": [
                {
                    "subject_id": str(result.subject_id),
                    "average": result.average,
                    "coefficient": result.coefficient,
                }
                for result in record.subject_results
            ],
            "general_average": record.general_average,
            "failed_subjects": record.failed_subjects,
            "credits_obtained": record.credits_obtained,
            "total_credits": record.total_credits,
            "status": record.status.value,
            "version": record.version,
            "grading_scale": record.grading_scale,
            "policy_profile_id": str(record.policy_profile_id) if record.policy_profile_id else None,
            "policy_version": record.policy_version,
            "policy_snapshot_json": record.policy_snapshot_json,
        }

    @staticmethod
    def to_domain(data: dict) -> StudentAcademicRecord:
        subject_results = tuple(
            SubjectResult(
                subject_id=UUID(result["subject_id"]),
                average=result["average"],
                coefficient=result["coefficient"],
                grading_scale=data.get("grading_scale", 20.0),
            )
            for result in data["subject_results"]
        )

        return StudentAcademicRecord(
            tenant_id=UUID(data["tenant_id"]),
            student_id=UUID(data["student_id"]),
            academic_period_id=UUID(data["academic_period_id"]),
            subject_results=subject_results,
            general_average=data["general_average"],
            failed_subjects=data["failed_subjects"],
            credits_obtained=data["credits_obtained"],
            total_credits=data["total_credits"],
            status=AcademicRecordStatus(data.get("status", "DRAFT")),
            version=data.get("version", 1),
            grading_scale=data.get("grading_scale", 20.0),
            policy_profile_id=UUID(data["policy_profile_id"]) if data.get("policy_profile_id") else None,
            policy_version=data.get("policy_version"),
            policy_snapshot_json=data.get("policy_snapshot_json"),
        )
