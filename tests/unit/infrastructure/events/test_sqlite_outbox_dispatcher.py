import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.academic.domain.events.subject_result_added import SubjectResultAdded
from src.academic.domain.events.subject_result_consolidated import SubjectResultConsolidated
from src.infrastructure.events.sqlite_outbox_dispatcher import SQLiteOutboxDispatcher
from src.infrastructure.events.sqlite_outbox_repository import SQLiteOutboxRepository
from src.infrastructure.persistence.database import SQLiteDatabase


def _database():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    tenant_id = uuid4()
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (str(tenant_id), "Outbox test", f"outbox-{tenant_id.hex}"),
        )
        connection.execute("CREATE TABLE test_projection (event_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, average REAL NOT NULL)")
        connection.execute("CREATE TABLE partial_effects (event_id TEXT)")
    return database, tenant_id


def _event(tenant_id):
    return SubjectResultAdded.create(
        occurred_at=datetime.now(timezone.utc), tenant_id=tenant_id,
        student_id=uuid4(), academic_period_id=uuid4(), subject_id=uuid4(),
        average=14.5, coefficient=3.0, record_version=4,
    )


def _enqueue(database, event):
    with database.connect() as connection:
        SQLiteOutboxRepository.enqueue(connection, event)


class ProjectionHandler:
    def handle(self, event, connection: sqlite3.Connection):
        connection.execute("""CREATE TABLE IF NOT EXISTS test_projection (
            event_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, average REAL NOT NULL
        )""")
        connection.execute(
            "INSERT INTO test_projection(event_id,tenant_id,average) VALUES(?,?,?)",
            (str(event.event_id), str(event.tenant_id), event.average),
        )


def test_dispatcher_commits_projection_and_inbox_once():
    database, tenant_id = _database()
    event = _event(tenant_id)
    _enqueue(database, event)
    dispatcher = SQLiteOutboxDispatcher(database)
    dispatcher.register(SubjectResultAdded, "test.academic-projection", ProjectionHandler())

    assert dispatcher.dispatch_pending() == 1
    assert dispatcher.dispatch_pending() == 0
    with database.connect() as connection:
        assert connection.execute("SELECT count(*) FROM test_projection").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM integration_inbox").fetchone()[0] == 1
        row = connection.execute(
            "SELECT status,attempt_count FROM integration_outbox WHERE event_id=?",
            (str(event.event_id),),
        ).fetchone()
    assert row["status"] == "DELIVERED"
    assert row["attempt_count"] == 0


def test_failed_consumer_rolls_back_side_effect_and_retries_then_dead_letters():
    database, tenant_id = _database()
    event = _event(tenant_id)
    _enqueue(database, event)

    class PartiallyFailingHandler:
        def handle(self, event, connection):
            connection.execute("CREATE TABLE IF NOT EXISTS partial_effects (event_id TEXT)")
            connection.execute("INSERT INTO partial_effects(event_id) VALUES(?)", (str(event.event_id),))
            raise RuntimeError("consumer unavailable")

    dispatcher = SQLiteOutboxDispatcher(database, max_attempts=2, retry_delay_seconds=0)
    dispatcher.register(SubjectResultAdded, "test.failing-consumer", PartiallyFailingHandler())

    assert dispatcher.dispatch_one()
    assert dispatcher.dispatch_one()
    with database.connect() as connection:
        assert connection.execute("SELECT count(*) FROM partial_effects").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM integration_inbox").fetchone()[0] == 0
        row = connection.execute(
            "SELECT status,attempt_count,last_error FROM integration_outbox WHERE event_id=?",
            (str(event.event_id),),
        ).fetchone()
    assert row["status"] == "DEAD"
    assert row["attempt_count"] == 2
    assert row["last_error"] == "RuntimeError"


def test_multiple_consumers_share_one_atomic_delivery_transaction():
    database, tenant_id = _database()
    event = _event(tenant_id)
    _enqueue(database, event)

    class SuccessfulHandler(ProjectionHandler):
        pass

    class FailingHandler:
        def handle(self, event, connection):
            raise RuntimeError("second consumer failed")

    dispatcher = SQLiteOutboxDispatcher(database, retry_delay_seconds=0)
    dispatcher.register(SubjectResultAdded, "test.first", SuccessfulHandler())
    dispatcher.register(SubjectResultAdded, "test.second", FailingHandler())

    assert dispatcher.dispatch_one()
    with database.connect() as connection:
        assert connection.execute("SELECT count(*) FROM test_projection").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM integration_inbox").fetchone()[0] == 0
        row = connection.execute("SELECT status,attempt_count FROM integration_outbox").fetchone()
    assert row["status"] == "RETRY"
    assert row["attempt_count"] == 1


def test_outbox_payload_is_immutable_but_delivery_state_can_change():
    database, tenant_id = _database()
    event = _event(tenant_id)
    _enqueue(database, event)
    with database.connect() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="payload is immutable"):
            connection.execute(
                "UPDATE integration_outbox SET payload_json='{}' WHERE event_id=?",
                (str(event.event_id),),
            )
        connection.execute(
            "UPDATE integration_outbox SET attempt_count=1 WHERE event_id=?",
            (str(event.event_id),),
        )

def test_dispatcher_rejects_payload_tenant_uid_mismatch_with_outbox_envelope():
    database, envelope_tenant_id = _database()
    payload_tenant_id = uuid4()
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (str(payload_tenant_id), "Foreign tenant", f"foreign-{payload_tenant_id.hex}"),
        )

    event = _event(payload_tenant_id)
    from src.infrastructure.events.codec import encode_integration_event
    from datetime import datetime, timezone

    encoded = encode_integration_event(event)
    now = datetime.now(timezone.utc).isoformat()
    with database.connect() as connection:
        connection.execute(
            """INSERT INTO integration_outbox (
                event_id, tenant_id, event_type, schema_version, aggregate_type,
                aggregate_id, occurred_at, payload_json, status, attempt_count,
                available_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', 0, ?, ?)""",
            (
                encoded.event_id, str(envelope_tenant_id), encoded.event_type,
                encoded.schema_version, encoded.aggregate_type, encoded.aggregate_id,
                encoded.occurred_at, encoded.payload_json, now, now,
            ),
        )

    dispatcher = SQLiteOutboxDispatcher(database, retry_delay_seconds=0)
    dispatcher.register(SubjectResultAdded, "test.tenant-guard", ProjectionHandler())
    assert dispatcher.dispatch_one()
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status, attempt_count, last_error FROM integration_outbox WHERE event_id=?",
            (encoded.event_id,),
        ).fetchone()
        assert connection.execute("SELECT count(*) FROM test_projection").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM integration_inbox").fetchone()[0] == 0
    assert row["status"] == "RETRY"
    assert row["attempt_count"] == 1
    assert row["last_error"] == "ValueError"


def test_unconsumed_known_event_is_visible_then_delivered_when_consumer_is_registered():
    database, tenant_id = _database()
    event = _event(tenant_id)
    _enqueue(database, event)
    dispatcher = SQLiteOutboxDispatcher(database)

    assert dispatcher.dispatch_one()
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status,attempt_count,last_error FROM integration_outbox WHERE event_id=?",
            (str(event.event_id),),
        ).fetchone()
    assert row["status"] == "NO_CONSUMER"
    assert row["attempt_count"] == 0
    assert "academic.subject_result_added" in row["last_error"]

    dispatcher.register(SubjectResultAdded, "test.academic-projection", ProjectionHandler())
    assert dispatcher.dispatch_one()
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status FROM integration_outbox WHERE event_id=?",
            (str(event.event_id),),
        ).fetchone()
    assert row["status"] == "DELIVERED"


def test_unknown_event_type_is_classified_without_retrying_forever():
    database, tenant_id = _database()
    now = datetime.now(timezone.utc).isoformat()
    event_id = str(uuid4())
    with database.connect() as connection:
        connection.execute(
            """INSERT INTO integration_outbox (
                event_id,tenant_id,event_type,schema_version,aggregate_type,aggregate_id,
                occurred_at,payload_json,status,attempt_count,available_at,created_at
            ) VALUES (?,?,'future.unregistered_event',1,'future','aggregate','now','{}','PENDING',0,?,?)""",
            (event_id, str(tenant_id), now, now),
        )
    dispatcher = SQLiteOutboxDispatcher(database)

    assert dispatcher.dispatch_one()
    assert not dispatcher.dispatch_one()
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status,attempt_count,last_error FROM integration_outbox WHERE event_id=?",
            (event_id,),
        ).fetchone()
    assert row["status"] == "UNKNOWN_TYPE"
    assert row["attempt_count"] == 0
    assert "future.unregistered_event" in row["last_error"]


def test_dispatcher_recognizes_subject_result_consolidated():
    assert SQLiteOutboxDispatcher._event_key(SubjectResultConsolidated) == (
        "academic.subject_result_consolidated"
    )
