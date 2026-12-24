import importlib
import pkgutil
from uuid import uuid4

from src.identity.domain.entities.user import User
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.persistence.migrations.runner import MigrationRunner
from src.infrastructure.repositories.sqlite_user_repository import SQLiteUserRepository


def _discover_before_092(runner: MigrationRunner, package_name: str) -> None:
    package = importlib.import_module(package_name)
    for module_info in pkgutil.iter_modules(
        package.__path__, package.__name__ + ".",
    ):
        module = importlib.import_module(module_info.name)
        if (
            hasattr(module, "version")
            and hasattr(module, "upgrade")
            and module.version != "092"
        ):
            runner.register_module(module)


def test_sqlite_upgrade_091_to_092_preserves_invitation_and_reopens_idempotently(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "edunova-migration-091-to-092.sqlite3"
    pre_migration = SQLiteDatabase(database_path)
    with monkeypatch.context() as patch:
        patch.setattr(MigrationRunner, "discover", _discover_before_092)
        pre_migration.initialize()

    connection = pre_migration.connect()
    tenant_id = str(uuid4())
    user_id = uuid4()
    invitation_id = str(uuid4())
    connection.execute(
        "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
        (tenant_id, "Migration 091", "migration-091-" + tenant_id[:8]),
    )
    SQLiteUserRepository(pre_migration).save(
        User(user_id, "migration-091@example.test", "hash", "ADMIN"), connection,
    )
    connection.execute(
        """INSERT INTO staff_invitations
           (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at)
           VALUES(?,?,?,'PROF',?,'PENDING','2027-01-01T00:00:00Z',?,'2026-12-18T00:00:00Z')""",
        (invitation_id, tenant_id, "existing-091@example.test", "token-091", str(user_id)),
    )
    version_091 = connection.execute(
        "SELECT MAX(version) AS version FROM schema_migrations",
    ).fetchone()["version"]
    admission_table_091 = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='admission_applications'",
    ).fetchone()
    connection.commit()
    connection.close()
    assert version_091 == "091"
    assert admission_table_091 is None

    migrated = SQLiteDatabase(database_path)
    migrated.initialize()
    connection = migrated.connect()
    version_092 = connection.execute(
        "SELECT MAX(version) AS version FROM schema_migrations",
    ).fetchone()["version"]
    invitation = connection.execute(
        "SELECT email,role,status FROM staff_invitations WHERE id=?",
        (invitation_id,),
    ).fetchone()
    admission_table_092 = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='admission_applications'",
    ).fetchone()
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    connection.close()
    assert version_092 == "092"
    assert tuple(invitation) == ("existing-091@example.test", "PROF", "PENDING")
    assert admission_table_092 is not None
    assert integrity == "ok"

    # A new database object represents an application restart after migration.
    reopened = SQLiteDatabase(database_path)
    reopened.initialize()
    connection = reopened.connect()
    version_after_restart = connection.execute(
        "SELECT MAX(version) AS version FROM schema_migrations",
    ).fetchone()["version"]
    invitation_after_restart = connection.execute(
        "SELECT email,role,status FROM staff_invitations WHERE id=?",
        (invitation_id,),
    ).fetchone()
    assert version_after_restart == "092"
    assert tuple(invitation_after_restart) == ("existing-091@example.test", "PROF", "PENDING")
    assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    connection.close()

