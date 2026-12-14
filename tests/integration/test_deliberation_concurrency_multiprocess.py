"""Phase 3.3.2 — Validation multi-processus de la concurrence des délibérations.

Deux processus indépendants (contexte spawn) partagent une base SQLite fichier
temporaire créée par pytest (tmp_path). Aucune base persistante du projet
n'est utilisée. Synchronisation explicite par fichiers : chaque enfant touche
son fichier « ready » une fois son repository construit, le parent écrit le
fichier « fire » pour déclencher les opérations simultanées.
"""
import json
import sqlite3
import time
from datetime import date, datetime, timezone
from multiprocessing import get_context
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from src.academic.application.use_cases.prepare_deliberation import PrepareDeliberation
from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_academic_record import (
    AcademicRecordStatus,
    StudentAcademicRecord,
)
from src.infrastructure.repositories.sqlite_deliberation_repository import (
    SQLiteDeliberationRepository,
)
from src.presentation.api.container import ApplicationContainer
from tests.support.tenant import TEST_TENANT_ID

OTHER_TENANT_ID = UUID("00000000-0000-0000-0000-000000000002")
ACTOR_ID = UUID("00000000-0000-0000-0000-00000000aaaa")
CREATOR_ID = UUID("00000000-0000-0000-0000-00000000bbbb")
JOIN_TIMEOUT_SECONDS = 120.0


@pytest.fixture()
def container(tmp_path):
    return ApplicationContainer(database_path=str(tmp_path / "concurrency.db"))


def _db_path(container) -> str:
    return str(container._database._database_path)


def _wait_for(path: Path, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    while not path.exists():
        if time.monotonic() > deadline:
            raise TimeoutError(f"Fichier d'attente absent : {path}")
        time.sleep(0.01)


def _write_result(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def _read_result(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _payload(tenant_id, student_id, period_id, record_version=1) -> dict:
    return {
        "tenant_id": str(tenant_id),
        "student_id": str(student_id),
        "period_id": str(period_id),
        "record_version": record_version,
    }


def _deliberation_from_payload(payload: dict):
    from src.academic.domain.entities.deliberation import Deliberation

    return Deliberation(
        student_id=UUID(payload["student_id"]),
        average=14.0,
        failed_subjects=0,
        decision=DeliberationDecision.ADMITTED,
        tenant_id=UUID(payload["tenant_id"]),
        academic_period_id=UUID(payload["period_id"]),
        record_version=payload["record_version"],
        created_by=CREATOR_ID,
        created_at=datetime.now(timezone.utc),
    )


def _build_repository(db_path: str) -> SQLiteDeliberationRepository:
    container = ApplicationContainer(database_path=db_path)
    return SQLiteDeliberationRepository(container._database)


def _save_worker(db_path, payload, ready_path, fire_path, result_path):
    try:
        repo = _build_repository(db_path)
        Path(ready_path).touch()
        _wait_for(Path(fire_path))
        try:
            saved = repo.save(_deliberation_from_payload(payload))
            result = {"ok": True, "id": str(saved.id), "status": saved.status.value, "error": None}
        except Exception as exc:
            result = {"ok": False, "id": None, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result = {"ok": False, "id": None, "status": None, "error": f"WORKER-BOOT {type(exc).__name__}: {exc}"}
    _write_result(Path(result_path), result)


def _validate_worker(db_path, deliberation_id, tenant_id, expected_version, ready_path, fire_path, result_path):
    try:
        repo = _build_repository(db_path)
        Path(ready_path).touch()
        _wait_for(Path(fire_path))
        try:
            validated = repo.validate(
                UUID(deliberation_id), UUID(tenant_id), expected_version, ACTOR_ID,
            )
            result = {"ok": True, "status": validated.status.value, "error": None}
        except Exception as exc:
            result = {"ok": False, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result = {"ok": False, "status": None, "error": f"WORKER-BOOT {type(exc).__name__}: {exc}"}
    _write_result(Path(result_path), result)


def _validate_after_appear_worker(db_path, payload, expected_version, ready_path, fire_path, result_path):
    try:
        repo = _build_repository(db_path)
        Path(ready_path).touch()
        _wait_for(Path(fire_path))
        try:
            tenant_id = UUID(payload["tenant_id"])
            deadline = time.monotonic() + 30.0
            existing = None
            while existing is None and time.monotonic() < deadline:
                existing = repo.find_for_record(
                    tenant_id,
                    UUID(payload["student_id"]),
                    UUID(payload["period_id"]),
                    payload["record_version"],
                )
                if existing is None:
                    time.sleep(0.005)
            if existing is None:
                result = {"ok": False, "status": None, "error": "Deliberation introuvable avant delai."}
            else:
                validated = repo.validate(existing.id, tenant_id, expected_version, ACTOR_ID)
                result = {"ok": True, "status": validated.status.value, "error": None}
        except Exception as exc:
            result = {"ok": False, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result = {"ok": False, "status": None, "error": f"WORKER-BOOT {type(exc).__name__}: {exc}"}
    _write_result(Path(result_path), result)


def _reject_worker(db_path, deliberation_id, tenant_id, expected_version, reason, ready_path, fire_path, result_path):
    try:
        repo = _build_repository(db_path)
        Path(ready_path).touch()
        _wait_for(Path(fire_path))
        try:
            rejected = repo.reject(
                UUID(deliberation_id), UUID(tenant_id), expected_version, ACTOR_ID, reason,
            )
            result = {"ok": True, "status": rejected.status.value, "error": None}
        except Exception as exc:
            result = {"ok": False, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result = {"ok": False, "status": None, "error": f"WORKER-BOOT {type(exc).__name__}: {exc}"}
    _write_result(Path(result_path), result)


def _prepare_worker(db_path, payload, ready_path, fire_path, result_path):
    try:
        container = ApplicationContainer(database_path=db_path)
        records = container._student_academic_record_repository()
        use_case = PrepareDeliberation(
            records, deliberations=SQLiteDeliberationRepository(container._database),
        )
        Path(ready_path).touch()
        _wait_for(Path(fire_path))
        try:
            prepared = use_case.execute(
                UUID(payload["tenant_id"]),
                UUID(payload["student_id"]),
                UUID(payload["period_id"]),
                actor_id=ACTOR_ID,
            )
            result = {"ok": True, "id": str(prepared.id), "status": prepared.status.value, "error": None}
        except Exception as exc:
            result = {"ok": False, "id": None, "status": None, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result = {"ok": False, "id": None, "status": None, "error": f"WORKER-BOOT {type(exc).__name__}: {exc}"}
    _write_result(Path(result_path), result)


def _lock_holder_worker(db_path, hold_seconds, ready_path):
    connection = sqlite3.connect(db_path, timeout=1.0)
    try:
        connection.execute("PRAGMA busy_timeout = 1000")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "INSERT INTO subjects (id, tenant_id, name, code, coefficient, active) "
            "VALUES ('lock-holder-row', ?, 'lock', 'LOCK-HOLDER', 1, 1)",
            (str(TEST_TENANT_ID),),
        )
        Path(ready_path).touch()
        time.sleep(hold_seconds)
        connection.rollback()
    finally:
        connection.close()


def seed_student_and_period(container, tenant_id=TEST_TENANT_ID):
    student_id, period_id = uuid4(), uuid4()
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


def count_deliberations(container, tenant_id=TEST_TENANT_ID) -> int:
    with container._database.connect() as connection:
        return connection.execute(
            "SELECT COUNT(*) AS n FROM academic_deliberations WHERE tenant_id = ?",
            (str(tenant_id),),
        ).fetchone()["n"]


def audit_event_count(container, deliberation_id) -> int:
    with container._database.connect() as connection:
        return connection.execute(
            "SELECT COUNT(*) AS n FROM lifecycle_audit_events "
            "WHERE aggregate_type = 'DELIBERATION' AND aggregate_id = ?",
            (str(deliberation_id),),
        ).fetchone()["n"]


def _spawn_two(ctx, target, args_list):
    processes = [ctx.Process(target=target, args=args) for args in args_list]
    for process in processes:
        process.start()
    return processes


def _join_and_check(processes, tmp_path, result_names):
    for process in processes:
        process.join(timeout=JOIN_TIMEOUT_SECONDS)
    for process in processes:
        assert process.exitcode == 0, "Un processus enfant s'est termine anormalement."
    return [_read_result(tmp_path / name) for name in result_names]


# --- Scenarios 1 a 4 : deux processus, meme preparation ---


def test_two_processes_same_preparation_create_single_row(container, tmp_path):
    student_id, period_id = seed_student_and_period(container)
    payload = _payload(TEST_TENANT_ID, student_id, period_id)
    ctx = get_context("spawn")
    db_path = _db_path(container)

    processes = _spawn_two(
        ctx, _save_worker,
        [
            (db_path, payload, tmp_path / "ready0", tmp_path / "fire", tmp_path / "result0.json"),
            (db_path, payload, tmp_path / "ready1", tmp_path / "fire", tmp_path / "result1.json"),
        ],
    )
    for index in range(2):
        _wait_for(tmp_path / f"ready{index}")
    (tmp_path / "fire").touch()
    results = _join_and_check(processes, tmp_path, ["result0.json", "result1.json"])

    assert all(item["ok"] for item in results), results
    assert all(item["error"] is None for item in results)
    assert results[0]["id"] == results[1]["id"]
    assert count_deliberations(container) == 1


# --- Scenario 5 : deux tenants differents en concurrence ---


def test_two_processes_different_tenants_no_contamination(container, tmp_path):
    student_a, period_a = seed_student_and_period(container, TEST_TENANT_ID)
    student_b, period_b = seed_student_and_period(container, OTHER_TENANT_ID)
    payload_a = _payload(TEST_TENANT_ID, student_a, period_a)
    payload_b = _payload(OTHER_TENANT_ID, student_b, period_b)
    ctx = get_context("spawn")
    db_path = _db_path(container)

    processes = _spawn_two(
        ctx, _save_worker,
        [
            (db_path, payload_a, tmp_path / "ready0", tmp_path / "fire", tmp_path / "result0.json"),
            (db_path, payload_b, tmp_path / "ready1", tmp_path / "fire", tmp_path / "result1.json"),
        ],
    )
    for index in range(2):
        _wait_for(tmp_path / f"ready{index}")
    (tmp_path / "fire").touch()
    results = _join_and_check(processes, tmp_path, ["result0.json", "result1.json"])

    assert all(item["ok"] for item in results), results
    assert results[0]["id"] != results[1]["id"]
    assert count_deliberations(container, TEST_TENANT_ID) == 1
    assert count_deliberations(container, OTHER_TENANT_ID) == 1


# --- Scenario 6 : deux preparations sequentielles ---


def test_sequential_preparations_return_same_deliberation(container):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    payload = _payload(TEST_TENANT_ID, student_id, period_id)

    first = repo.save(_deliberation_from_payload(payload))
    second = repo.save(_deliberation_from_payload(payload))

    assert second.id == first.id
    assert count_deliberations(container) == 1


# --- Scenario 7 : nouvelle version du dossier, nouvelle deliberation ---


def test_new_record_version_creates_new_deliberation(container):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)

    first = repo.save(_deliberation_from_payload(_payload(TEST_TENANT_ID, student_id, period_id, 1)))
    second = repo.save(_deliberation_from_payload(_payload(TEST_TENANT_ID, student_id, period_id, 2)))

    assert second.id != first.id
    assert count_deliberations(container) == 2


# --- Scenario 8 : REJECTED bloque la preparation sur la meme version ---


def test_rejected_deliberation_blocks_preparation_on_same_record_version(container):
    records = container._student_academic_record_repository()
    student_id, period_id = seed_student_and_period(container)
    records.save(
        StudentAcademicRecord(
            tenant_id=TEST_TENANT_ID,
            student_id=student_id,
            academic_period_id=period_id,
            subject_results=(),
            general_average=12,
            failed_subjects=0,
            credits_obtained=0,
            total_credits=30,
            status=AcademicRecordStatus.VALIDATED,
            version=3,
        )
    )
    repo = SQLiteDeliberationRepository(container._database)
    use_case = PrepareDeliberation(records, deliberations=repo)

    first = use_case.execute(TEST_TENANT_ID, student_id, period_id, actor_id=ACTOR_ID)
    repo.reject(first.id, TEST_TENANT_ID, 1, ACTOR_ID, "Decision retractee")

    with pytest.raises(ValueError, match="rejet"):
        use_case.execute(TEST_TENANT_ID, student_id, period_id, actor_id=ACTOR_ID)

    assert count_deliberations(container) == 1
    final = repo.find_by_id(first.id, TEST_TENANT_ID)
    assert final.status.value == "REJECTED"


# --- Concurrence du cycle de vie ---


def test_two_processes_validate_only_one_succeeds(container, tmp_path):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    saved = repo.save(_deliberation_from_payload(_payload(TEST_TENANT_ID, student_id, period_id)))
    ctx = get_context("spawn")
    db_path = _db_path(container)

    processes = _spawn_two(
        ctx, _validate_worker,
        [
            (db_path, str(saved.id), str(TEST_TENANT_ID), 1, tmp_path / "ready0", tmp_path / "fire", tmp_path / "result0.json"),
            (db_path, str(saved.id), str(TEST_TENANT_ID), 1, tmp_path / "ready1", tmp_path / "fire", tmp_path / "result1.json"),
        ],
    )
    for index in range(2):
        _wait_for(tmp_path / f"ready{index}")
    (tmp_path / "fire").touch()
    results = _join_and_check(processes, tmp_path, ["result0.json", "result1.json"])

    succeeded = [item for item in results if item["ok"]]
    failed = [item for item in results if not item["ok"]]
    assert len(succeeded) == 1
    assert len(failed) == 1
    # Le perdant est refuse soit par la garde SQL (DeliberationConcurrencyError),
    # soit par la garde d'entite avant l'UPDATE (ValueError) selon l'ordre
    # d'entree dans BEGIN IMMEDIATE. Les deux sont des refus metier, pas un 500.
    assert (
        "DeliberationConcurrencyError" in failed[0]["error"]
        or "ValueError" in failed[0]["error"]
    ), failed[0]

    final = repo.find_by_id(saved.id, TEST_TENANT_ID)
    assert final.status.value == "VALIDATED"
    assert final.version == 2
    assert audit_event_count(container, saved.id) == 1


def test_validate_and_reject_simultaneously_only_one_transition(container, tmp_path):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    saved = repo.save(_deliberation_from_payload(_payload(TEST_TENANT_ID, student_id, period_id)))
    ctx = get_context("spawn")
    db_path = _db_path(container)

    processes = [
        ctx.Process(
            target=_validate_worker,
            args=(db_path, str(saved.id), str(TEST_TENANT_ID), 1, tmp_path / "ready0", tmp_path / "fire", tmp_path / "result0.json"),
        ),
        ctx.Process(
            target=_reject_worker,
            args=(db_path, str(saved.id), str(TEST_TENANT_ID), 1, "Refus simultane", tmp_path / "ready1", tmp_path / "fire", tmp_path / "result1.json"),
        ),
    ]
    for process in processes:
        process.start()
    for index in range(2):
        _wait_for(tmp_path / f"ready{index}")
    (tmp_path / "fire").touch()
    results = _join_and_check(processes, tmp_path, ["result0.json", "result1.json"])

    succeeded = [item for item in results if item["ok"]]
    failed = [item for item in results if not item["ok"]]
    assert len(succeeded) == 1
    assert len(failed) == 1

    final = repo.find_by_id(saved.id, TEST_TENANT_ID)
    assert final.status.value in ("VALIDATED", "REJECTED")
    assert final.status.value == succeeded[0]["status"]
    assert final.version == 2
    assert audit_event_count(container, saved.id) == 1


def test_prepare_and_validate_concurrently_stay_consistent(container, tmp_path):
    records = container._student_academic_record_repository()
    student_id, period_id = seed_student_and_period(container)
    records.save(
        StudentAcademicRecord(
            tenant_id=TEST_TENANT_ID,
            student_id=student_id,
            academic_period_id=period_id,
            subject_results=(),
            general_average=12,
            failed_subjects=0,
            credits_obtained=0,
            total_credits=30,
            status=AcademicRecordStatus.VALIDATED,
            version=3,
        )
    )
    payload = _payload(TEST_TENANT_ID, student_id, period_id)
    ctx = get_context("spawn")
    db_path = _db_path(container)

    processes = [
        ctx.Process(
            target=_prepare_worker,
            args=(db_path, payload, tmp_path / "ready0", tmp_path / "fire", tmp_path / "result0.json"),
        ),
        ctx.Process(
            target=_validate_after_appear_worker,
            args=(db_path, _payload(TEST_TENANT_ID, student_id, period_id, 3), 1, tmp_path / "ready1", tmp_path / "fire", tmp_path / "result1.json"),
        ),
    ]
    for process in processes:
        process.start()
    for index in range(2):
        _wait_for(tmp_path / f"ready{index}")
    (tmp_path / "fire").touch()
    results = _join_and_check(processes, tmp_path, ["result0.json", "result1.json"])

    prepare_result, validate_result = results
    assert prepare_result["ok"], prepare_result
    # La validation peut gagner (deja persistee) ou perdre (introuvable) :
    # seuls deux issue de course coherentes sont acceptees.
    assert prepare_result["status"] == "PREPARED"
    if validate_result["ok"]:
        assert validate_result["status"] == "VALIDATED"
        assert audit_event_count(container, UUID(prepare_result["id"])) == 1
    else:
        assert "DeliberationConcurrencyError" in validate_result["error"]
        assert audit_event_count(container, UUID(prepare_result["id"])) == 0
    assert count_deliberations(container) == 1


# --- Erreurs SQLite reelles entre processus ---


def test_long_write_lock_releases_and_save_succeeds_after_transient_busy(container, tmp_path):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    payload = _payload(TEST_TENANT_ID, student_id, period_id)
    ctx = get_context("spawn")

    holder = ctx.Process(
        target=_lock_holder_worker,
        args=(_db_path(container), 6.0, tmp_path / "lock_ready"),
    )
    holder.start()
    _wait_for(tmp_path / "lock_ready")

    started = time.monotonic()
    saved = repo.save(_deliberation_from_payload(payload))
    elapsed = time.monotonic() - started

    holder.join(timeout=JOIN_TIMEOUT_SECONDS)
    assert holder.exitcode == 0
    assert saved is not None
    assert elapsed < 12.0, f"Retry non borne : {elapsed:.2f}s"
    assert count_deliberations(container) == 1


def test_persistent_write_lock_exhausts_bounded_retries(container, tmp_path):
    repo = SQLiteDeliberationRepository(container._database)
    student_id, period_id = seed_student_and_period(container)
    payload = _payload(TEST_TENANT_ID, student_id, period_id)
    ctx = get_context("spawn")

    # Le verrou doit depasser la fenetre totale de retry (3 x 5 s de
    # busy_timeout + delais ~ 15,2 s) pour que les tentatives soient
    # toutes refusees ; 20 s garantissent l'epuisement.
    holder = ctx.Process(
        target=_lock_holder_worker,
        args=(_db_path(container), 20.0, tmp_path / "lock_ready"),
    )
    holder.start()
    _wait_for(tmp_path / "lock_ready")

    started = time.monotonic()
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        repo.save(_deliberation_from_payload(payload))
    elapsed = time.monotonic() - started

    holder.join(timeout=JOIN_TIMEOUT_SECONDS)
    assert holder.exitcode == 0
    assert elapsed < 25.0, f"Retries non bornes : {elapsed:.2f}s"
    assert count_deliberations(container) == 0


def test_foreign_key_violation_is_propagated_without_idempotent_treatment(container):
    repo = SQLiteDeliberationRepository(container._database)
    unknown_student = uuid4()

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        repo.save(_deliberation_from_payload(_payload(TEST_TENANT_ID, unknown_student, uuid4())))

    assert count_deliberations(container) == 0
