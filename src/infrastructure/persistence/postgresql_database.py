"""PostgreSQL connection backend for the existing EduNova repositories."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from typing import Any

import psycopg
from psycopg_pool import ConnectionPool

from src.infrastructure.persistence.postgresql_schema import (
    latest_postgresql_schema,
    translate_sqlite_trigger,
)


_ADVISORY_LOCK_KEY = 728_319_041
_EXPECTED_SCHEMA_VERSION = "092"


def _apply_postgresql_091_upgrade(connection: PostgreSQLConnection) -> None:
    """Apply the additive 090→091 schema change to existing PostgreSQL installs."""
    connection.execute(
        "ALTER TABLE integration_outbox DROP CONSTRAINT IF EXISTS integration_outbox_status_check"
    )
    connection.execute(
        """ALTER TABLE integration_outbox ADD CONSTRAINT integration_outbox_status_check
           CHECK (status IN (
               'PENDING','PROCESSING','RETRY','NO_CONSUMER',
               'UNKNOWN_TYPE','DELIVERED','DEAD'
           ))"""
    )
    connection.execute("ALTER TABLE integration_outbox ADD COLUMN IF NOT EXISTS correlation_id TEXT")
    connection.execute("ALTER TABLE integration_outbox ADD COLUMN IF NOT EXISTS causation_id TEXT")
    connection.execute("ALTER TABLE integration_outbox ADD COLUMN IF NOT EXISTS actor_id TEXT")
    connection.execute("""
        CREATE TABLE student_annual_promotion_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
            student_id TEXT NOT NULL,
            annual_review_id TEXT NOT NULL,
            source_enrollment_id TEXT NOT NULL,
            source_assignment_id TEXT NOT NULL,
            target_enrollment_id TEXT NOT NULL,
            target_assignment_id TEXT NOT NULL,
            source_year_id TEXT NOT NULL,
            target_year_id TEXT NOT NULL,
            source_class_id TEXT NOT NULL,
            target_class_id TEXT NOT NULL,
            source_option_id TEXT,
            target_option_id TEXT,
            actor_user_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            UNIQUE (tenant_id, annual_review_id),
            UNIQUE (tenant_id, target_enrollment_id),
            UNIQUE (tenant_id, target_assignment_id)
        )
    """)
    connection.execute(
        "CREATE INDEX ix_student_annual_promotion_student "
        "ON student_annual_promotion_audit(tenant_id, student_id, occurred_at)"
    )
    for trigger_sql in (
        """CREATE TRIGGER trg_student_annual_promotion_audit_append_only_update
           BEFORE UPDATE ON student_annual_promotion_audit
           BEGIN
               SELECT RAISE(ABORT, 'annual promotion audit is append-only');
           END""",
        """CREATE TRIGGER trg_student_annual_promotion_audit_append_only_delete
           BEFORE DELETE ON student_annual_promotion_audit
           BEGIN
               SELECT RAISE(ABORT, 'annual promotion audit is append-only');
           END""",
    ):
        function, trigger = translate_sqlite_trigger(trigger_sql)
        connection.execute(function)
        connection.execute(trigger)
    connection.execute(
        "INSERT INTO schema_migrations(version, applied_at) "
        "VALUES (?, to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD\"T\"HH24:MI:SSOF'))",
        ("091",),
    )


def _apply_postgresql_092_upgrade(connection: PostgreSQLConnection) -> None:
    """Apply only the additive 091→092 admission DDL to an existing database."""
    ddl, _ = latest_postgresql_schema()
    admission_ddl = [
        statement for statement in ddl
        if re.search(r"\b(?:admission_|trg_admission_)", statement, re.I)
    ]
    if not admission_ddl:
        raise RuntimeError("Le schéma PostgreSQL 092 n’a pas produit son DDL d’admission.")
    for statement in admission_ddl:
        connection.execute(statement)
    connection.execute(
        "ALTER TABLE staff_invitations DROP CONSTRAINT IF EXISTS staff_invitations_role_check"
    )
    connection.execute(
        """ALTER TABLE staff_invitations ADD CONSTRAINT staff_invitations_role_check
           CHECK (role IN ('ADMIN','DIRECTION','PROF','ACCOUNTANT','CASHIER','SECRETARIAT'))"""
    )
    connection.execute(
        "INSERT INTO schema_migrations(version, applied_at) "
        "VALUES (?, to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD\"T\"HH24:MI:SSOF'))",
        ("092",),
    )
_NOCASE_LIKE = re.compile(
    r"\b(?P<column>[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?)"
    r"\s+LIKE\s+(?P<parameter>\?)\s+COLLATE\s+NOCASE\b",
    re.IGNORECASE,
)
_NOCASE_COLUMN = re.compile(
    r"\b(?P<column>[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?)"
    r"\s+COLLATE\s+NOCASE\b",
    re.IGNORECASE,
)
_SQLITE_DATE_WITH_MODIFIER = re.compile(
    r"\bdate\(\s*'now'\s*,\s*'(?P<offset>[+-]?\d+)\s+days?'\s*\)",
    re.IGNORECASE,
)
_SQLITE_DATE_COLUMN = re.compile(
    r"\bdate\(\s*(?P<column>[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?)\s*\)",
    re.IGNORECASE,
)


def _qmark_to_psycopg(sql: str) -> str:
    """Replace DB-API qmark placeholders without touching quoted text."""
    result: list[str] = []
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False
    index = 0
    while index < len(sql):
        character = sql[index]
        next_character = sql[index + 1] if index + 1 < len(sql) else ""

        if in_line_comment:
            result.append(character)
            if character in "\r\n":
                in_line_comment = False
            index += 1
            continue
        if in_block_comment:
            result.append(character)
            if character == "*" and next_character == "/":
                result.append(next_character)
                in_block_comment = False
                index += 2
            else:
                index += 1
            continue
        if in_single:
            result.append(character)
            if character == "'" and next_character == "'":
                result.append(next_character)
                index += 2
                continue
            if character == "'":
                in_single = False
            index += 1
            continue
        if in_double:
            result.append(character)
            if character == '"' and next_character == '"':
                result.append(next_character)
                index += 2
                continue
            if character == '"':
                in_double = False
            index += 1
            continue

        if character == "-" and next_character == "-":
            result.extend((character, next_character))
            in_line_comment = True
            index += 2
        elif character == "/" and next_character == "*":
            result.extend((character, next_character))
            in_block_comment = True
            index += 2
        elif character == "'":
            result.append(character)
            in_single = True
            index += 1
        elif character == '"':
            result.append(character)
            in_double = True
            index += 1
        elif character == "?":
            result.append("%s")
            index += 1
        else:
            result.append(character)
            index += 1
    return "".join(result)


def translate_sqlite_query(sql: str) -> str:
    """Translate SQLite syntax still used by EduNova repository adapters."""
    translated = sql.strip()
    if re.match(r"^BEGIN\s+IMMEDIATE\s*;?$", translated, flags=re.I):
        return f"SELECT pg_advisory_xact_lock({_ADVISORY_LOCK_KEY})"

    # SQLite's IS operator is null-safe equality. PostgreSQL spells this
    # explicitly and accepts it for both NULL and ordinary values.
    translated = re.sub(r"\bIS\s+NOT\s+\?", "IS DISTINCT FROM ?", translated, flags=re.I)
    translated = re.sub(r"\bIS\s+\?", "IS NOT DISTINCT FROM ?", translated, flags=re.I)
    translated = re.sub(
        r"\?\s+IS\s+(NOT\s+)?NULL",
        lambda match: "?::text IS " + ("NOT " if match.group(1) else "") + "NULL",
        translated,
        flags=re.I,
    )

    translated = _NOCASE_LIKE.sub(
        lambda match: f"LOWER({match.group('column')}) LIKE LOWER(?)", translated
    )
    translated = _NOCASE_COLUMN.sub(
        lambda match: f"LOWER({match.group('column')})", translated
    )

    translated = _SQLITE_DATE_WITH_MODIFIER.sub(
        lambda match: (
            "(CURRENT_DATE + INTERVAL '"
            + match.group("offset")
            + " days')::date"
        ),
        translated,
    )
    translated = re.sub(
        r"\bdate\(\s*'now'\s*\)",
        "to_char(CURRENT_DATE, 'YYYY-MM-DD')",
        translated,
        flags=re.I,
    )
    translated = _SQLITE_DATE_COLUMN.sub(
        lambda match: f"SUBSTRING({match.group('column')}, 1, 10)::date", translated
    )
    translated = re.sub(
        r"\bdate\(\s*\?\s*\)", "?::date", translated, flags=re.I
    )
    translated = re.sub(
        r"\bdatetime\(\s*'now'\s*\)",
        "to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')",
        translated,
        flags=re.I,
    )

    ignore_insert = re.match(
        r"^(?P<prefix>\s*)INSERT\s+OR\s+IGNORE\s+INTO\b",
        translated,
        re.IGNORECASE,
    )
    if ignore_insert:
        translated = re.sub(
            r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b",
            "INSERT INTO",
            translated,
            count=1,
            flags=re.IGNORECASE,
        )
        if not re.search(r"\bON\s+CONFLICT\b", translated, re.IGNORECASE):
            semicolon = translated.rstrip().endswith(";")
            translated = translated.rstrip().rstrip(";").rstrip()
            translated += " ON CONFLICT DO NOTHING"
            if semicolon:
                translated += ";"

    return _qmark_to_psycopg(translated)


class _HybridRow(dict[str, Any]):
    """Mapping-compatible result row that also supports SQLite row indexes."""

    def __init__(self, names: Sequence[str], values: Sequence[Any]):
        super().__init__(zip(names, values))
        self._ordered_values = tuple(values)

    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, int):
            return self._ordered_values[key]
        return super().__getitem__(key)


def _hybrid_row_factory(cursor: Any):
    names = tuple(column.name for column in cursor.description or ())

    def build_row(values: Sequence[Any]) -> _HybridRow:
        return _HybridRow(names, values)

    return build_row


def _raise_compatible_database_error(error: Exception) -> None:
    if isinstance(error, psycopg.IntegrityError):
        raise sqlite3.IntegrityError(str(error)) from error
    if isinstance(error, psycopg.OperationalError):
        raise sqlite3.OperationalError(str(error)) from error
    if isinstance(error, psycopg.ProgrammingError):
        raise sqlite3.ProgrammingError(str(error)) from error
    raise error


class PostgreSQLConnection:
    """Small DB-API-compatible wrapper used by the existing SQLite repositories."""

    def __init__(self, pool: ConnectionPool):
        self._pool = pool
        self._lease = pool.connection()
        self._connection: psycopg.Connection[Any] | None = None
        self._closed = False

    def _ensure_open(self) -> psycopg.Connection[Any]:
        if self._closed:
            raise RuntimeError("PostgreSQL connection lease is already closed")
        if self._connection is None:
            self._connection = self._lease.__enter__()
        return self._connection

    def __enter__(self) -> PostgreSQLConnection:
        self._ensure_open()
        return self

    def __exit__(self, exception_type, exception, traceback) -> bool | None:
        if self._closed:
            return None
        self._closed = True
        try:
            return self._lease.__exit__(exception_type, exception, traceback)
        except Exception as error:
            _raise_compatible_database_error(error)
            raise

    def execute(self, sql: str, parameters: Sequence[Any] | None = None):
        connection = self._ensure_open()
        translated = translate_sqlite_query(sql)
        try:
            return connection.execute(translated, parameters)
        except Exception as error:
            _raise_compatible_database_error(error)
            raise

    def executemany(self, sql: str, parameters: Sequence[Sequence[Any]]):
        connection = self._ensure_open()
        translated = translate_sqlite_query(sql)
        try:
            with connection.cursor() as cursor:
                return cursor.executemany(translated, parameters)
        except Exception as error:
            _raise_compatible_database_error(error)
            raise

    def commit(self) -> None:
        self._ensure_open().commit()

    def rollback(self) -> None:
        self._ensure_open().rollback()

    @property
    def in_transaction(self) -> bool:
        if self._connection is None or self._closed:
            return False
        return self._connection.info.transaction_status != psycopg.pq.TransactionStatus.IDLE

    def close(self) -> None:
        if self._closed:
            return
        if self._connection is None:
            self._closed = True
            return
        self._connection.rollback()
        self.__exit__(None, None, None)


class PostgreSQLDatabase:
    """Connection pool and first-install schema bootstrap for PostgreSQL."""

    def __init__(
        self,
        database_url: str,
        *,
        min_pool_size: int = 1,
        max_pool_size: int = 10,
    ):
        if not database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("EDUNOVA_DATABASE_URL doit être une URL PostgreSQL.")
        if min_pool_size < 1 or max_pool_size < min_pool_size:
            raise ValueError("La taille de la piscine PostgreSQL est invalide.")
        self._pool = ConnectionPool(
            conninfo=database_url,
            min_size=min_pool_size,
            max_size=max_pool_size,
            kwargs={"row_factory": _hybrid_row_factory},
            open=True,
        )

    def connect(self) -> PostgreSQLConnection:
        return PostgreSQLConnection(self._pool)

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("SELECT pg_advisory_xact_lock(?)", (_ADVISORY_LOCK_KEY,))
            history_table = connection.execute(
                "SELECT to_regclass('public.schema_migrations') AS table_name"
            ).fetchone()
            if history_table and history_table["table_name"]:
                latest = connection.execute(
                    "SELECT MAX(version) AS version FROM schema_migrations"
                ).fetchone()
                if latest is not None and latest["version"] == "090":
                    _apply_postgresql_091_upgrade(connection)
                    _apply_postgresql_092_upgrade(connection)
                    return
                if latest is not None and latest["version"] == "091":
                    _apply_postgresql_092_upgrade(connection)
                    return
                if latest is None or latest["version"] != _EXPECTED_SCHEMA_VERSION:
                    found = latest["version"] if latest else None
                    raise RuntimeError(
                        "Le schéma PostgreSQL EduNova n'est pas à jour "
                        f"(attendu {_EXPECTED_SCHEMA_VERSION}, trouvé {found})."
                    )
                return

            ddl, migrations = latest_postgresql_schema()
            for statement in ddl:
                connection.execute(statement)
            for version, applied_at in migrations:
                connection.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                    (version, applied_at),
                )

    def close(self) -> None:
        self._pool.close()


def create_database(
    database_url: str | None,
    database_path: str,
    *,
    min_pool_size: int = 1,
    max_pool_size: int = 10,
):
    if database_url:
        return PostgreSQLDatabase(
            database_url,
            min_pool_size=min_pool_size,
            max_pool_size=max_pool_size,
        )
    from src.infrastructure.persistence.database import SQLiteDatabase

    return SQLiteDatabase(database_path)
