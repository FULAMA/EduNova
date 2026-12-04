import json
from datetime import datetime
from uuid import UUID

from src.academic.application.interfaces.academic_governance_repository import AcademicGovernanceRepository
from src.academic.domain.entities.academic_policy_version import AcademicPolicyVersion
from src.academic.domain.entities.academic_profile import AcademicProfile
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAcademicGovernanceRepository(AcademicGovernanceRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save_policy(self, policy: AcademicPolicyVersion) -> AcademicPolicyVersion:
        with self._database.connect() as connection:
            connection.execute(
                "UPDATE academic_policies SET active = 0 WHERE tenant_id = ?",
                (str(policy.tenant_id),),
            )
            connection.execute(
                """
                INSERT INTO academic_policies (
                    id, tenant_id, version, grading_scale, passing_average,
                    minimum_subject_average, max_failed_subjects, rounding_precision,
                    active, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT (tenant_id, id) DO UPDATE SET active = 1
                """,
                (
                    str(policy.id),
                    str(policy.tenant_id),
                    policy.version,
                    policy.policy.grading_scale,
                    policy.policy.passing_average,
                    policy.policy.minimum_subject_average,
                    policy.policy.max_failed_subjects,
                    policy.policy.rounding_precision,
                    str(policy.created_by) if policy.created_by else None,
                    policy.created_at.isoformat(),
                ),
            )
        return policy

    def get_active_policy(self, tenant_id: UUID) -> AcademicPolicyVersion | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM academic_policies
                WHERE tenant_id = ? AND active = 1
                ORDER BY version DESC LIMIT 1
                """,
                (str(tenant_id),),
            ).fetchone()
        return self._map_policy(row) if row else None

    def list_policies(self, tenant_id: UUID) -> tuple[AcademicPolicyVersion, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM academic_policies WHERE tenant_id = ? ORDER BY version DESC",
                (str(tenant_id),),
            ).fetchall()
        return tuple(self._map_policy(row) for row in rows)

    def save_profile(self, profile: AcademicProfile) -> AcademicProfile:
        with self._database.connect() as connection:
            connection.execute(
                """
                INSERT INTO academic_profiles (
                    id, tenant_id, level, program, academic_option_id, version,
                    periods_profile, policy_id, active, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT (tenant_id, id) DO UPDATE SET
                    periods_profile = excluded.periods_profile,
                    policy_id = excluded.policy_id,
                    active = 1
                """,
                (
                    str(profile.id),
                    str(profile.tenant_id),
                    profile.level,
                    profile.program,
                    str(profile.academic_option_id) if profile.academic_option_id else None,
                    profile.version,
                    json.dumps(profile.periods_profile, sort_keys=True),
                    str(profile.policy_id) if profile.policy_id else None,
                    str(profile.created_by) if profile.created_by else None,
                    profile.created_at.isoformat(),
                ),
            )
        return profile

    def get_profile(
        self,
        tenant_id: UUID,
        level: str,
        program: str | None,
        academic_option_id: UUID | None,
    ) -> AcademicProfile | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM academic_profiles
                WHERE tenant_id = ? AND level = ? AND
                      program IS ? AND
                      ((academic_option_id IS NULL AND ? IS NULL)
                       OR academic_option_id = ?)
                      AND active = 1
                ORDER BY version DESC LIMIT 1
                """,
                (
                    str(tenant_id),
                    level,
                    program,
                    str(academic_option_id) if academic_option_id else None,
                    str(academic_option_id) if academic_option_id else None,
                ),
            ).fetchone()
        return self._map_profile(row) if row else None

    @staticmethod
    def _map_policy(row) -> AcademicPolicyVersion:
        policy = AcademicPolicy(
            grading_scale=float(row["grading_scale"]),
            passing_average=float(row["passing_average"]),
            minimum_subject_average=float(row["minimum_subject_average"]),
            max_failed_subjects=int(row["max_failed_subjects"]),
            rounding_precision=int(row["rounding_precision"]),
        )
        return AcademicPolicyVersion(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            version=int(row["version"]),
            policy=policy,
            active=bool(row["active"]),
            created_by=UUID(row["created_by"]) if row["created_by"] else None,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    @staticmethod
    def _map_profile(row) -> AcademicProfile:
        return AcademicProfile(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            level=row["level"],
            program=row["program"],
            academic_option_id=UUID(row["academic_option_id"]) if row["academic_option_id"] else None,
            version=int(row["version"]),
            periods_profile=json.loads(row["periods_profile"]),
            policy_id=UUID(row["policy_id"]) if row["policy_id"] else None,
            active=bool(row["active"]),
            created_by=UUID(row["created_by"]) if row["created_by"] else None,
            created_at=datetime.fromisoformat(row["created_at"]),
        )
