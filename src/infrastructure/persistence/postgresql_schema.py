"""Build PostgreSQL DDL from EduNova's current SQLite migration chain.

The existing migration modules are SQLite-specific.  A fresh PostgreSQL
installation is bootstrapped from the fully migrated in-memory SQLite schema;
the trigger converter below preserves the invariants enforced by SQLite
triggers.  New schema changes must update this converter and its tests before
the PostgreSQL backend is enabled in production.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

import sqlglot
from sqlglot import errors as sqlglot_errors

from src.infrastructure.persistence.database import SQLiteDatabase


_TRIGGER_PATTERN = re.compile(
    r"^\s*CREATE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?P<name>[A-Za-z_][A-Za-z_0-9]*)\s+"
    r"(?P<timing>BEFORE|AFTER)\s+"
    r"(?P<event>INSERT|DELETE|UPDATE(?:\s+OF\s+[A-Za-z_][A-Za-z_0-9,\s]*?)?)\s+"
    r"ON\s+(?P<table>[A-Za-z_][A-Za-z_0-9]*)\s+"
    r"(?:FOR\s+EACH\s+ROW\s+)?"
    r"(?:WHEN\s+(?P<condition>.*?))?\s*"
    r"BEGIN\s+(?P<body>.*?)\s+END\s*;?\s*$",
    re.IGNORECASE | re.DOTALL,
)
_RAISE_PATTERN = re.compile(
    r"^\s*SELECT\s+RAISE\(\s*(?:ABORT|FAIL|ROLLBACK)\s*,\s*"
    r"(?P<message>'(?:[^']|'')*')\s*\)\s*$",
    re.IGNORECASE | re.DOTALL,
)
_NOCASE_UNIQUE_PATTERN = re.compile(
    r",\s*UNIQUE\s*\((?P<columns>[^()]*)\bCOLLATE\s+NOCASE\s*\)",
    re.IGNORECASE,
)
_NOCASE_COLUMN_PATTERN = re.compile(
    r"(?P<column>[A-Za-z_][A-Za-z_0-9]*)\s+COLLATE\s+NOCASE",
    re.IGNORECASE,
)


def _postgres_expression(expression: str) -> str:
    """Translate SQLite's two-valued comparison spellings used in triggers."""
    expression = re.sub(
        r"\b(NEW|OLD)\.([A-Za-z_][A-Za-z_0-9]*)\s+IS\s+NOT\s+"
        r"(NEW|OLD)\.([A-Za-z_][A-Za-z_0-9]*)\b",
        r"\1.\2 IS DISTINCT FROM \3.\4",
        expression,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"\b(NEW|OLD)\.([A-Za-z_][A-Za-z_0-9]*)\s+IS\s+"
        r"(NEW|OLD)\.([A-Za-z_][A-Za-z_0-9]*)\b",
        r"\1.\2 IS NOT DISTINCT FROM \3.\4",
        expression,
        flags=re.IGNORECASE,
    )


def _split_statements(script: str) -> list[str]:
    statements: list[str] = []
    start = 0
    in_single_quote = False
    in_double_quote = False
    index = 0
    while index < len(script):
        character = script[index]
        if character == "'" and not in_double_quote:
            if in_single_quote and index + 1 < len(script) and script[index + 1] == "'":
                index += 2
                continue
            in_single_quote = not in_single_quote
        elif character == '"' and not in_single_quote:
            if in_double_quote and index + 1 < len(script) and script[index + 1] == '"':
                index += 2
                continue
            in_double_quote = not in_double_quote
        elif character == ";" and not in_single_quote and not in_double_quote:
            statement = script[start:index].strip()
            if statement:
                statements.append(statement)
            start = index + 1
        index += 1
    tail = script[start:].strip()
    if tail:
        statements.append(tail)
    return statements


def translate_sqlite_trigger(statement: str) -> tuple[str, str]:
    """Return a PostgreSQL trigger function and trigger statement.

    EduNova's current trigger set consists of row-level guards and immutable
    audit rules, with one timestamp-maintenance trigger.  Unsupported trigger
    forms fail closed so a future migration cannot silently drop a rule.
    """
    match = _TRIGGER_PATTERN.match(statement)
    if match is None:
        raise ValueError("Unsupported SQLite trigger syntax")

    name = match.group("name")
    event = re.sub(r"\s+", " ", match.group("event").strip().upper())
    condition = match.group("condition")
    body = match.group("body").strip().rstrip(";").strip()
    timing = match.group("timing").upper()

    if name == "trg_school_profiles_updated_at":
        # SQLite's AFTER trigger updates the same table. PostgreSQL recursively
        # fires that trigger for nested UPDATE statements, so assign NEW before
        # the row is written instead.
        if not condition or "NEW.updated_at" not in condition or "OLD.updated_at" not in condition:
            raise ValueError("Unexpected school profile timestamp trigger")
        timing = "BEFORE"
        postgres_body = [
            "NEW.updated_at := to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS');"
        ]
    else:
        statements = _split_statements(body)
        postgres_body = []
        for item in statements:
            raise_match = _RAISE_PATTERN.match(item)
            if raise_match is not None:
                message = raise_match.group("message")
                postgres_body.append(f"RAISE EXCEPTION USING MESSAGE = {message};")
                continue

            if re.match(r"^UPDATE\s+", item, re.IGNORECASE):
                postgres_body.append(item + ";")
                continue

            raise ValueError(f"Unsupported body in SQLite trigger {name!r}")

    if condition:
        postgres_body.insert(0, f"IF {_postgres_expression(condition.strip())} THEN")
        postgres_body.append("END IF;")

    event_sql = event
    return_value = "OLD" if event.startswith("DELETE") else "NEW"
    function_name = f"edunova_trigger_{name}"
    function = (
        f"CREATE OR REPLACE FUNCTION {function_name}() RETURNS trigger "
        "LANGUAGE plpgsql AS $edunova$\n"
        "BEGIN\n"
        + "\n".join(f"    {line}" for line in postgres_body)
        + f"\n    RETURN {return_value};\nEND;\n$edunova$"
    )
    trigger = (
        f"CREATE TRIGGER {name} {timing} {event_sql} "
        f"ON {match.group('table')} FOR EACH ROW "
        f"EXECUTE FUNCTION {function_name}()"
    )
    return function, trigger


def _table_statements(
    name: str,
    statement: str,
) -> tuple[str, list[str]]:
    """Convert a table and lift SQLite case-insensitive unique constraints."""
    expression_indexes: list[str] = []

    def replace_constraint(match: re.Match[str]) -> str:
        columns = match.group("columns")
        names = [part.strip() for part in columns.split(",")]
        converted: list[str] = []
        for position, column in enumerate(names):
            if position == len(names) - 1:
                column = f"LOWER({column})"
            converted.append(column)
        index_name = f"uq_{name}_nocase_{len(expression_indexes) + 1}"
        expression_indexes.append(
            f"CREATE UNIQUE INDEX {index_name} ON {name} ({', '.join(converted)})"
        )
        return ""

    statement = _NOCASE_UNIQUE_PATTERN.sub(replace_constraint, statement)
    statement = _NOCASE_COLUMN_PATTERN.sub(
        lambda match: f"LOWER({match.group('column')})", statement
    )
    return statement, expression_indexes


def _transpile_ddl(statement: str) -> str:
    statement = re.sub(
        r"\bJSON_VALID\(\s*([A-Za-z_][A-Za-z_0-9]*)\s*\)",
        r"(\1::jsonb IS NOT NULL)",
        statement,
        flags=re.IGNORECASE,
    )
    statement = re.sub(
        r"\bDEFAULT\s+CURRENT_TIMESTAMP\b",
        "DEFAULT (to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS'))",
        statement,
        flags=re.IGNORECASE,
    )
    translated = sqlglot.transpile(
        statement,
        read="sqlite",
        write="postgres",
        unsupported_level=sqlglot_errors.ErrorLevel.RAISE,
    )
    if len(translated) != 1 or not translated[0].strip():
        raise ValueError("SQLite DDL did not produce one PostgreSQL statement")
    return translated[0].strip().rstrip(";")


def build_postgresql_schema(
    sqlite_connection: sqlite3.Connection,
) -> tuple[list[str], Sequence[tuple[str, str]]]:
    """Build current PostgreSQL DDL and migration versions from SQLite schema."""
    rows = sqlite_connection.execute(
        """
        SELECT type, name, tbl_name, sql
        FROM sqlite_master
        WHERE sql IS NOT NULL
          AND name NOT LIKE 'sqlite_%'
        ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name
        """
    ).fetchall()

    tables: list[tuple[str, str]] = []
    indexes: list[tuple[str, str, str]] = []
    triggers: list[tuple[str, str]] = []
    for row in rows:
        kind, name, statement = row["type"], row["name"], row["sql"]
        if kind == "table":
            tables.append((name, statement))
        elif kind == "index":
            indexes.append((name, row["tbl_name"], statement))
        elif kind == "trigger":
            triggers.append((name, statement))

    table_pattern = re.compile(
        r'^CREATE TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?'
        r'(?P<name>[A-Za-z_][A-Za-z_0-9]*)',
        re.IGNORECASE,
    )
    table_by_name: dict[str, str] = {}
    for name, statement in tables:
        table_match = table_pattern.match(statement)
        if table_match is None:
            raise ValueError(f"Unsupported SQLite table declaration {name!r}")
        table_by_name[table_match.group("name")] = statement

    reference_pattern = re.compile(
        r'\bREFERENCES\s+["`]?([A-Za-z_][A-Za-z_0-9]*)', re.IGNORECASE
    )
    dependencies = {
        name: {
            reference for reference in reference_pattern.findall(statement)
            if reference in table_by_name and reference != name
        }
        for name, statement in table_by_name.items()
    }
    ordered_tables: list[str] = []
    pending_tables = set(table_by_name)
    while pending_tables:
        ready = sorted(
            name for name in pending_tables
            if dependencies[name].issubset(ordered_tables)
        )
        if not ready:
            raise ValueError(
                "PostgreSQL table dependency cycle: "
                + ", ".join(sorted(pending_tables))
            )
        selected = ready[0]
        ordered_tables.append(selected)
        pending_tables.remove(selected)

    ddl: list[str] = []
    lifted_indexes: list[str] = []
    for name in ordered_tables:
        statement = table_by_name[name]
        converted, case_insensitive_indexes = _table_statements(name, statement)
        ddl.append(_transpile_ddl(converted))
        lifted_indexes.extend(case_insensitive_indexes)
        for _, table_name, index_statement in indexes:
            if table_name != name:
                continue
            index_statement = _NOCASE_COLUMN_PATTERN.sub(
                lambda match: f"LOWER({match.group('column')})", index_statement
            )
            ddl.append(_transpile_ddl(index_statement))
    ddl.extend(lifted_indexes)

    for _, statement in triggers:
        function, trigger = translate_sqlite_trigger(statement)
        ddl.extend((function, trigger))

    migrations = sqlite_connection.execute(
        "SELECT version FROM schema_migrations ORDER BY version"
    ).fetchall()
    versions = tuple((row["version"], datetime.now(timezone.utc).isoformat()) for row in migrations)
    return ddl, versions


def latest_postgresql_schema() -> tuple[list[str], Sequence[tuple[str, str]]]:
    """Build a disposable, current SQLite schema and translate its DDL."""
    database = SQLiteDatabase(":memory:")
    database.initialize()
    connection: Any = database.connect()
    try:
        return build_postgresql_schema(connection)
    finally:
        connection.close()
