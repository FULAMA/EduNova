import re

from src.infrastructure.persistence.postgresql_schema import latest_postgresql_schema
from src.infrastructure.persistence.postgresql_database import _apply_postgresql_091_upgrade


def test_current_sqlite_migrations_generate_postgresql_schema():
    statements, versions = latest_postgresql_schema()

    assert len(versions) == 92
    assert versions[-1][0] == "092"
    assert any(re.match(r'create table\s+["`]?students', statement, re.I) for statement in statements)
    assert any(re.match(r'create table\s+["`]?tenants', statement, re.I) for statement in statements)
    assert any("CREATE TRIGGER trg_billing_payments_no_update" in statement for statement in statements)
    table_statements = [statement for statement in statements if statement.upper().startswith("CREATE TABLE")]
    table_positions = {
        re.search(r'CREATE TABLE\s+["`]?([A-Za-z_][A-Za-z_0-9]*)', statement, re.I).group(1): index
        for index, statement in enumerate(table_statements)
    }
    assert table_positions["students"] < table_positions["billing_charges"]
    assert table_positions["billing_charges"] < table_positions["billing_payments"]
    assert all("COLLATE NOCASE" not in statement.upper() for statement in statements)
    assert all("JSON_VALID" not in statement.upper() for statement in statements)
    assert all("RAISE(" not in statement.upper() for statement in statements)
    assert all("IF NONE THEN" not in statement.upper() for statement in statements)
    assert any(
        re.match(r'create table\s+["`]?student_annual_promotion_audit', statement, re.I)
        for statement in statements
    )
    assert any("correlation_id" in statement and "integration_outbox" in statement
               for statement in statements if statement.upper().startswith("CREATE TABLE"))
    assert any(re.match(r'create table\s+["`]?admission_applications', statement, re.I)
               for statement in statements)
    assert any("SECRETARIAT" in statement and "staff_invitations" in statement
               for statement in statements)


def test_case_insensitive_unique_constraints_are_postgresql_expression_indexes():
    statements, _ = latest_postgresql_schema()

    assert any(
        statement == (
            "CREATE UNIQUE INDEX uq_academic_calendars_nocase_1 "
            "ON academic_calendars (tenant_id, LOWER(name))"
        )
        for statement in statements
    )
    assert any(
        "LOWER(name)" in statement and "uq_academic_period_name_per_year" in statement
        for statement in statements
    )


def test_school_profile_timestamp_trigger_is_non_recursive_in_postgresql():
    statements, _ = latest_postgresql_schema()
    function = next(
        statement
        for statement in statements
        if "edunova_trigger_trg_school_profiles_updated_at" in statement
        and statement.startswith("CREATE OR REPLACE FUNCTION")
    )
    trigger = next(
        statement
        for statement in statements
        if statement.startswith("CREATE TRIGGER trg_school_profiles_updated_at")
    )

    assert "NEW.updated_at := to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS');" in function
    assert "UPDATE school_profiles" not in function
    assert "CREATE TRIGGER trg_school_profiles_updated_at BEFORE UPDATE" in trigger


def test_postgresql_090_upgrade_adds_promotion_audit_and_outbox_contract():
    class RecordingConnection:
        def __init__(self):
            self.statements = []

        def execute(self, statement, parameters=None):
            self.statements.append((statement, parameters))

    connection = RecordingConnection()
    _apply_postgresql_091_upgrade(connection)
    sql = "\n".join(statement for statement, _ in connection.statements)

    assert "DROP CONSTRAINT IF EXISTS integration_outbox_status_check" in sql
    assert "ADD COLUMN IF NOT EXISTS correlation_id TEXT" in sql
    assert "CREATE TABLE student_annual_promotion_audit" in sql
    assert "CREATE TRIGGER trg_student_annual_promotion_audit_append_only_update" in sql
    assert "CREATE TRIGGER trg_student_annual_promotion_audit_append_only_delete" in sql
    assert connection.statements[-1][1] == ("091",)
