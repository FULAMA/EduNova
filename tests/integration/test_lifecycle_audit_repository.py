from datetime import datetime, timezone
from uuid import uuid4

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)
from src.shared.domain.lifecycle import create_lifecycle_event


def test_aggregate_audit_reads_are_always_tenant_scoped():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant_a, tenant_b, aggregate_id, actor_id = uuid4(), uuid4(), uuid4(), uuid4()
    repository = SQLiteLifecycleAuditRepository(db)

    with db.connect() as conn:
        for tenant_id, slug in ((tenant_a, "audit-a"), (tenant_b, "audit-b")):
            conn.execute(
                "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                (str(tenant_id), "Audit school", f"{slug}-{tenant_id.hex}"),
            )
        for tenant_id, status in ((tenant_a, "ACTIVE"), (tenant_b, "CLOSED")):
            event = create_lifecycle_event(
                aggregate_type="ACADEMIC_PERIOD",
                aggregate_id=aggregate_id,
                tenant_id=tenant_id,
                from_status="DRAFT",
                to_status=status,
                actor_id=actor_id,
                actor_role="ADMIN",
                allowed_roles=frozenset({"ADMIN"}),
                occurred_at=datetime(2026, 12, 16, tzinfo=timezone.utc),
            )
            repository.save_event(event, conn)

    events = repository.list_for_aggregate("ACADEMIC_PERIOD", aggregate_id, tenant_a)
    assert len(events) == 1
    assert events[0].tenant_id == tenant_a
    assert events[0].to_status == "ACTIVE"
    db._connection.close()
