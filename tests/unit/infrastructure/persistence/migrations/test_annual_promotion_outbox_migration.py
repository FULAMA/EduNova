import sqlite3

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase


def test_migration_091_adds_audited_promotion_and_explicit_outbox_states():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    with database.connect() as connection:
        columns = {
            row["name"] for row in connection.execute(
                "PRAGMA table_info(integration_outbox)"
            ).fetchall()
        }
        assert {"correlation_id", "causation_id", "actor_id"}.issubset(columns)
        version = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
        ).fetchone()[0]
        assert version == "091"
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='student_annual_promotion_audit'"
        ).fetchone() is not None

        tenant_id = "migration-091-tenant"
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (tenant_id, "Migration", "migration-091-tenant"),
        )
        row_template = (
            "INSERT INTO integration_outbox (event_id,tenant_id,event_type,schema_version,"
            "aggregate_type,aggregate_id,occurred_at,payload_json,status,attempt_count,"
            "available_at,created_at) VALUES(?,?,?,1,'aggregate','id','now','{}',?,0,'now','now')"
        )
        for index, status in enumerate((
            "PENDING", "PROCESSING", "RETRY", "NO_CONSUMER", "UNKNOWN_TYPE", "DELIVERED", "DEAD",
        )):
            connection.execute(row_template, (f"event-{index}", tenant_id, "future.type", status))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            connection.execute(row_template, ("invalid-event", tenant_id, "future.type", "INVALID"))
