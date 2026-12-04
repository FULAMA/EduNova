from datetime import datetime, timezone
from uuid import uuid4

from src.academic.domain.entities.academic_profile import AcademicProfile
from src.academic.domain.entities.academic_policy_version import AcademicPolicyVersion
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.identity.domain.entities.parent_student_link import (
    ParentStudentLink,
    ParentStudentLinkStatus,
)
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_academic_governance_repository import (
    SQLiteAcademicGovernanceRepository,
)
from src.infrastructure.repositories.sqlite_parent_student_link_repository import (
    SQLiteParentStudentLinkRepository,
)
from src.shared.application.outbox import SQLiteOutbox
from src.academic.domain.events.subject_result_added import SubjectResultAdded


def test_academic_governance_persists_active_policy_and_profile() -> None:
    database = SQLiteDatabase(":memory:")
    database.initialize()
    repository = SQLiteAcademicGovernanceRepository(database)
    tenant_id = uuid4()
    actor_id = uuid4()

    policy = AcademicPolicyVersion(
        id=uuid4(),
        tenant_id=tenant_id,
        version=3,
        policy=AcademicPolicy(passing_average=12.0, minimum_subject_average=9.0),
        active=True,
        created_by=actor_id,
        created_at=datetime.now(timezone.utc),
    )
    repository.save_policy(policy)

    active = repository.get_active_policy(tenant_id)
    assert active is not None
    assert active.version == 3
    assert active.policy.passing_average == 12.0

    profile = AcademicProfile(
        id=uuid4(),
        tenant_id=tenant_id,
        level="SECONDARY",
        program="GENERAL",
        academic_option_id=None,
        version=1,
        periods_profile={"periods": ["TRIMESTER_1"]},
        policy_id=policy.id,
        active=True,
        created_by=actor_id,
        created_at=datetime.now(timezone.utc),
    )
    repository.save_profile(profile)

    loaded = repository.get_profile(tenant_id, "SECONDARY", "GENERAL", None)
    assert loaded is not None
    assert loaded.policy_id == policy.id
    assert loaded.periods_profile["periods"] == ["TRIMESTER_1"]


def test_parent_link_verification_and_revocation_are_audited() -> None:
    database = SQLiteDatabase(":memory:")
    database.initialize()
    repository = SQLiteParentStudentLinkRepository(database)
    tenant_id = uuid4()
    parent_id = uuid4()
    student_id = uuid4()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)

    with database.connect() as connection:
        connection.execute(
            "INSERT OR IGNORE INTO users(id,email,password_hash,role,is_active,two_factor_enabled) "
            "VALUES(?,?,?,?,?,?)",
            (str(parent_id), "parent@example.test", "hash", "PARENT", 1, 0),
        )
        connection.execute(
            "INSERT OR IGNORE INTO users(id,email,password_hash,role,is_active,two_factor_enabled) "
            "VALUES(?,?,?,?,?,?)",
            (str(actor_id), "admin@example.test", "hash", "ADMIN", 1, 0),
        )
        connection.execute(
            "INSERT OR IGNORE INTO students(id,tenant_id,first_name,last_name,email,phone,active) "
            "VALUES(?,?,?,?,?,?,?)",
            (str(student_id), str(tenant_id), "Ada", "Lovelace", None, None, 1),
        )

    link = ParentStudentLink.create(
        tenant_id=tenant_id,
        parent_user_id=parent_id,
        student_id=student_id,
        relationship_type="MOTHER",
        created_by=actor_id,
    )
    repository.save(link)

    verified = repository.verify(tenant_id, parent_id, student_id, actor_id, now)
    assert verified.status is ParentStudentLinkStatus.VERIFIED
    assert repository.is_parent_of(tenant_id, parent_id, student_id)

    revoked = repository.revoke(tenant_id, parent_id, student_id, actor_id, now)
    assert revoked.status is ParentStudentLinkStatus.REVOKED
    assert not repository.is_parent_of(tenant_id, parent_id, student_id)


def test_domain_outbox_persists_and_marks_event() -> None:
    database = SQLiteDatabase(":memory:")
    database.initialize()
    outbox = SQLiteOutbox(database)
    tenant_id = uuid4()
    event = SubjectResultAdded.create(
        tenant_id=tenant_id,
        student_id=uuid4(),
        academic_period_id=uuid4(),
        subject_id=uuid4(),
        average=15.0,
        coefficient=2.0,
        record_version=1,
        occurred_at=datetime.now(timezone.utc),
    )

    record = outbox.append(event, tenant_id)
    pending = outbox.pending()

    assert len(pending) == 1
    assert pending[0].event_type == "SubjectResultAdded"
    outbox.mark_processed(record.id)
    assert outbox.pending() == ()
