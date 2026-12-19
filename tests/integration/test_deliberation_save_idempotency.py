"""Phase 3.3.1 — Tests ciblés de l'idempotence de SQLiteDeliberationRepository.save.

Base SQLite fichier temporaire isolée (tmp_path de pytest) — aucune base du projet.
Scénarios : conflit UNIQUE attendu (retour de l'existant), concordance métier,
propagation des autres IntegrityError, retry BUSY/LOCKED borné, rollback sans
effet résiduel, configuration busy_timeout.
"""
import sqlite3
import threading
import time
from uuid import UUID
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from uuid import uuid4

import pytest

from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.deliberation import Deliberation, DeliberationDecision, DeliberationScope
from src.infrastructure.repositories.sqlite_deliberation_repository import (
    _SAVE_MAX_ATTEMPTS,
    SQLiteDeliberationRepository,
)
from src.presentation.api.container import ApplicationContainer
from tests.support.tenant import TEST_TENANT_ID

OTHER_TENANT_ID = UUID("00000000-0000-0000-0000-000000000002")


@pytest.fixture()
def container(tmp_path):
    return ApplicationContainer(database_path=str(tmp_path / "deliberations-test.db"))


def make_deliberation(tenant_id=TEST_TENANT_ID, student_id=None, period_id=None,
                      record_version=1, **overrides):
    defaults = dict(
        student_id=student_id or uuid4(),
        average=14.0,
        failed_subjects=0,
        decision=DeliberationDecision.ADMITTED,
        tenant_id=tenant_id,
        academic_period_id=period_id or uuid4(),
        record_version=record_version,
        created_by=uuid4(),
        created_at=datetime.now(timezone.utc),
    )
    defaults.update(overrides)
    return Deliberation(**defaults)


def seed_student_and_period(container, tenant_id=TEST_TENANT_ID):
    student_id, period_id = uuid4(), uuid4()
    seed_student_and_period_for(container, tenant_id, student_id, period_id)
    return student_id, period_id


def seed_student_and_period_for(container, tenant_id, student_id, period_id):
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, active) "
            "VALUES (?, ?, ?, ?, NULL, 1)",
            (str(student_id), str(tenant_id), "Test", "Student"),
        )
    container._academic_period_repository().save(
        AcademicPeriod(period_id, tenant_id, "Periode test", date(2026, 9, 1), date(2026, 12, 20))
    )
    return student_id, period_id


def count_rows(container, tenant_id=TEST_TENANT_ID):
    with container._database.connect() as connection:
        return connection.execute(
            "SELECT COUNT(*) AS n FROM academic_deliberations WHERE tenant_id = ?",
            (str(tenant_id),),
        ).fetchone()["n"]


def test_expected_unique_conflict_returns_existing(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    first = repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    second = repository.save(
        make_deliberation(student_id=student_id, period_id=period_id, created_by=uuid4())
    )

    assert second.id == first.id
    assert second.created_by == first.created_by
    assert count_rows(container) == 1


def test_saved_conflict_concordance_of_business_context(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    first = repository.save(
        make_deliberation(student_id=student_id, period_id=period_id, record_version=3)
    )

    replayed = repository.save(
        make_deliberation(student_id=student_id, period_id=period_id, record_version=3)
    )

    assert replayed.tenant_id == first.tenant_id == TEST_TENANT_ID
    assert replayed.student_id == first.student_id == student_id
    assert replayed.academic_period_id == first.academic_period_id == period_id
    assert replayed.record_version == first.record_version == 3


def test_new_record_version_creates_new_row(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    repository.save(make_deliberation(student_id=student_id, period_id=period_id, record_version=1))

    repository.save(make_deliberation(student_id=student_id, period_id=period_id, record_version=2))

    assert count_rows(container) == 2


def test_unexpected_integrity_error_is_propagated(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        repository.save(make_deliberation(student_id=uuid4(), period_id=period_id))

    assert count_rows(container) == 0


def test_other_tenant_same_student_context_is_independent(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    other_student_id, other_period_id = seed_student_and_period(
        container, tenant_id=OTHER_TENANT_ID,
    )
    repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    other = repository.save(
        make_deliberation(
            tenant_id=OTHER_TENANT_ID,
            student_id=other_student_id,
            period_id=other_period_id,
        )
    )

    assert count_rows(container, TEST_TENANT_ID) == 1
    assert count_rows(container, OTHER_TENANT_ID) == 1
    assert other.id != repository.find_for_record(
        TEST_TENANT_ID, student_id, period_id, 1,
    ).id


def test_transient_lock_error_is_retried_then_succeeds(container, monkeypatch):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    original_insert = repository._insert
    calls = {"n": 0}

    def flaky_insert(deliberation):
        calls["n"] += 1
        if calls["n"] == 1:
            raise sqlite3.OperationalError("database is locked")
        return original_insert(deliberation)

    monkeypatch.setattr(repository, "_insert", flaky_insert)
    start = time.monotonic()

    saved = repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    assert saved.id is not None
    assert calls["n"] == 2
    assert count_rows(container) == 1
    assert time.monotonic() - start >= 0.05


def test_persistent_lock_error_is_raised_after_bounded_retries(container, monkeypatch):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    calls = {"n": 0}

    def locked_insert(deliberation):
        calls["n"] += 1
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(repository, "_insert", locked_insert)

    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    assert calls["n"] == _SAVE_MAX_ATTEMPTS
    assert count_rows(container) == 0


def test_unique_conflict_without_visible_row_is_raised_after_bounded_retries(
    container, monkeypatch,
):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    calls = {"n": 0}

    def conflicting_insert(deliberation):
        calls["n"] += 1
        raise sqlite3.IntegrityError(
            "UNIQUE constraint failed: academic_deliberations.tenant_id, "
            "academic_deliberations.student_id, academic_deliberations.academic_period_id, "
            "academic_deliberations.record_version, academic_deliberations.version"
        )

    monkeypatch.setattr(repository, "_insert", conflicting_insert)

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    assert calls["n"] == _SAVE_MAX_ATTEMPTS
    assert count_rows(container) == 0


def test_check_constraint_violation_is_not_treated_as_idempotent(container, monkeypatch):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)

    def check_violation(deliberation):
        raise sqlite3.IntegrityError(
            "CHECK constraint failed: academic_deliberations"
        )

    monkeypatch.setattr(repository, "_insert", check_violation)

    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        repository.save(make_deliberation(student_id=student_id, period_id=period_id))

    assert count_rows(container) == 0


def test_concurrent_saves_create_a_single_row(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    barrier = threading.Barrier(2, timeout=10)

    def prepare():
        barrier.wait()
        return repository.save(
            make_deliberation(student_id=student_id, period_id=period_id)
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(prepare) for _ in range(2)]
        results = [future.result(timeout=30) for future in futures]

    assert results[0].id == results[1].id
    assert count_rows(container) == 1


def test_busy_timeout_pragma_is_configured(container):
    from src.infrastructure.persistence.database import SQLiteDatabase

    for database in (container._database, SQLiteDatabase(":memory:")):
        connection = database.connect()
        try:
            value = connection.execute("PRAGMA busy_timeout").fetchone()[0]
            assert value == 5000, database._database_path
        finally:
            if database._database_path != ":memory:":
                connection.close()


def test_same_record_version_cannot_be_reused_for_a_different_deliberation_scope(container):
    repository = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    repository.save(make_deliberation(
        student_id=student_id, period_id=period_id, record_version=3,
        scope=DeliberationScope.PERIOD,
    ))

    with pytest.raises(ValueError, match="portée différente"):
        repository.save(make_deliberation(
            student_id=student_id, period_id=period_id, record_version=3,
            scope=DeliberationScope.ANNUAL,
        ))

    assert count_rows(container) == 1
