from src.infrastructure.persistence.postgresql_database import (
    _ADVISORY_LOCK_KEY,
    _qmark_to_psycopg,
    translate_sqlite_query,
)


def test_qmark_converter_preserves_question_marks_in_quoted_values_and_comments():
    assert _qmark_to_psycopg(
        "SELECT '?' AS literal, \"?\" AS identifier -- ?\nWHERE id=?"
    ) == "SELECT '?' AS literal, \"?\" AS identifier -- ?\nWHERE id=%s"


def test_case_insensitive_search_uses_lower_in_postgresql():
    assert translate_sqlite_query(
        "SELECT id FROM subjects WHERE name LIKE ? COLLATE NOCASE"
    ) == "SELECT id FROM subjects WHERE LOWER(name) LIKE LOWER(%s)"


def test_case_insensitive_ordering_uses_lower_in_postgresql():
    assert translate_sqlite_query(
        "SELECT id FROM students ORDER BY last_name COLLATE NOCASE"
    ) == "SELECT id FROM students ORDER BY LOWER(last_name)"


def test_sqlite_null_safe_comparison_uses_postgresql_distinct_operators():
    assert translate_sqlite_query(
        "SELECT id FROM academic_periods WHERE academic_year_id IS ?"
    ) == "SELECT id FROM academic_periods WHERE academic_year_id IS NOT DISTINCT FROM %s"
    assert translate_sqlite_query(
        "SELECT id FROM academic_periods WHERE academic_year_id IS NOT ?"
    ) == "SELECT id FROM academic_periods WHERE academic_year_id IS DISTINCT FROM %s"
    assert translate_sqlite_query(
        "SELECT id FROM academic_periods WHERE (? IS NULL OR academic_year_id=?)"
    ) == "SELECT id FROM academic_periods WHERE (%s::text IS NULL OR academic_year_id=%s)"


def test_sqlite_dates_translate_to_postgresql_date_expressions():
    assert translate_sqlite_query(
        "SELECT id FROM billing_payments WHERE date(recorded_at) >= date(?)"
    ) == "SELECT id FROM billing_payments WHERE SUBSTRING(recorded_at, 1, 10)::date >= %s::date"
    assert translate_sqlite_query(
        "SELECT date('now', '-30 days')"
    ) == "SELECT (CURRENT_DATE + INTERVAL '-30 days')::date"


def test_sqlite_ignore_insert_and_immediate_write_transaction_are_preserved():
    assert translate_sqlite_query(
        "INSERT OR IGNORE INTO consumed_tokens (jti) VALUES (?)"
    ) == "INSERT INTO consumed_tokens (jti) VALUES (%s) ON CONFLICT DO NOTHING"
    assert translate_sqlite_query("BEGIN IMMEDIATE") == (
        f"SELECT pg_advisory_xact_lock({_ADVISORY_LOCK_KEY})"
    )
