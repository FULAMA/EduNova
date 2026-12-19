import sqlite3

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase


def _database() -> sqlite3.Connection:
    database = SQLiteDatabase(":memory:")
    database.initialize()
    connection = database.connect()
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _tenant_and_class(connection: sqlite3.Connection, tenant_id: str) -> None:
    connection.execute(
        "INSERT INTO tenants (id, name, slug, active) VALUES (?, ?, ?, 1)",
        (tenant_id, f"Établissement {tenant_id}", tenant_id),
    )
    connection.execute(
        "INSERT INTO academic_classes (id, tenant_id, name) VALUES (?, ?, ?)",
        (f"class-{tenant_id}", tenant_id, "Classe existante"),
    )


def _profile(connection: sqlite3.Connection, tenant_id: str, profile_id: str, status: str = "DRAFT") -> None:
    connection.execute(
        """
        INSERT INTO academic_structure_profiles
            (id, tenant_id, name, version, status)
        VALUES (?, ?, ?, 1, ?)
        """,
        (profile_id, tenant_id, f"Structure {profile_id}", status),
    )


def _grade(connection: sqlite3.Connection, tenant_id: str, profile_id: str, node_id: str) -> None:
    connection.execute(
        """
        INSERT INTO academic_structure_nodes
            (id, tenant_id, profile_id, node_type, code, name)
        VALUES (?, ?, ?, 'GRADE', ?, ?)
        """,
        (node_id, tenant_id, profile_id, node_id, f"Niveau {node_id}"),
    )


def test_migration_057_creates_tenant_scoped_versioned_structure() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")
    _profile(connection, "tenant-a", "profile-a")
    _grade(connection, "tenant-a", "profile-a", "grade-a")
    connection.execute(
        """
        INSERT INTO academic_class_structure_assignments
            (tenant_id, academic_class_id, profile_id, grade_node_id)
        VALUES ('tenant-a', 'class-tenant-a', 'profile-a', 'grade-a')
        """
    )
    assert connection.execute(
        "SELECT count(*) FROM academic_class_structure_assignments"
    ).fetchone()[0] == 1


def test_structure_profile_unique_active_per_tenant_but_not_globally() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")
    _tenant_and_class(connection, "tenant-b")
    _profile(connection, "tenant-a", "active-a", "ACTIVE")
    _profile(connection, "tenant-b", "active-b", "ACTIVE")
    _profile(connection, "tenant-a", "draft-a", "DRAFT")

    with pytest.raises(sqlite3.IntegrityError):
        _profile(connection, "tenant-a", "second-active-a", "ACTIVE")


def test_class_cannot_be_assigned_to_grade_from_another_profile() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")
    _profile(connection, "tenant-a", "profile-a")
    _profile(connection, "tenant-a", "profile-b")
    _grade(connection, "tenant-a", "profile-b", "grade-b")

    with pytest.raises(sqlite3.IntegrityError, match="must reference a grade"):
        connection.execute(
            """
            INSERT INTO academic_class_structure_assignments
                (tenant_id, academic_class_id, profile_id, grade_node_id)
            VALUES ('tenant-a', 'class-tenant-a', 'profile-a', 'grade-b')
            """
        )


def test_active_structure_nodes_are_immutable_and_archived_profile_cannot_reactivate() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")
    _profile(connection, "tenant-a", "profile-a")
    _grade(connection, "tenant-a", "profile-a", "grade-a")
    connection.execute(
        "UPDATE academic_structure_profiles SET status = 'ACTIVE' WHERE tenant_id = 'tenant-a' AND id = 'profile-a'"
    )

    with pytest.raises(sqlite3.IntegrityError, match="only draft"):
        connection.execute(
            "UPDATE academic_structure_nodes SET name = 'Altéré' WHERE tenant_id = 'tenant-a' AND id = 'grade-a'"
        )

    connection.execute(
        "UPDATE academic_structure_profiles SET status = 'ARCHIVED' WHERE tenant_id = 'tenant-a' AND id = 'profile-a'"
    )
    with pytest.raises(sqlite3.IntegrityError, match="cannot be reactivated"):
        connection.execute(
            "UPDATE academic_structure_profiles SET status = 'ACTIVE' WHERE tenant_id = 'tenant-a' AND id = 'profile-a'"
        )


def test_legacy_classes_remain_unclassified_after_migration() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")

    assert connection.execute(
        "SELECT count(*) FROM academic_class_structure_assignments"
    ).fetchone()[0] == 0


def test_structure_nodes_cannot_be_shared_across_tenants() -> None:
    connection = _database()
    _tenant_and_class(connection, "tenant-a")
    _tenant_and_class(connection, "tenant-b")
    _profile(connection, "tenant-a", "profile-a")
    _grade(connection, "tenant-a", "profile-a", "grade-a")

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO academic_class_structure_assignments
                (tenant_id, academic_class_id, profile_id, grade_node_id)
            VALUES ('tenant-b', 'class-tenant-b', 'profile-a', 'grade-a')
            """
        )
