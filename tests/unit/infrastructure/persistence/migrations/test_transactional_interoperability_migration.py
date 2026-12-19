from src.infrastructure.persistence.database import SQLiteDatabase


def test_migration_070_creates_tenant_scoped_outbox_and_inbox():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    with database.connect() as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        assert "integration_outbox" in tables
        assert "integration_inbox" in tables
        version = connection.execute(
            "SELECT 1 FROM schema_migrations WHERE version='070'"
        ).fetchone()
    assert version is not None
    database.initialize()


def test_migration_070_restricts_outbox_status_and_inbox_duplicates():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    tenant_id = "outbox-tenant"
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (tenant_id, "Outbox", "outbox-tenant"),
        )
        try:
            connection.execute(
                """INSERT INTO integration_outbox(
                    event_id,tenant_id,event_type,schema_version,aggregate_type,aggregate_id,
                    occurred_at,payload_json,status,attempt_count,available_at,created_at
                ) VALUES('e1',?,'test.event',1,'test.aggregate','a1','now','{}','INVALID',0,'now','now')""",
                (tenant_id,),
            )
        except Exception as exc:
            assert "CHECK constraint failed" in str(exc)
        else:
            raise AssertionError("Invalid outbox status was accepted")
