import sqlite3

from src.infrastructure.persistence.migrations.versions.migration_086_student_personal_details import upgrade
from tests.integration.test_academic_structures_http import client_for


DETAILS = {
    "post_name": "Mbuyi",
    "birth_date": "2012-04-15",
    "birth_place": "Kinshasa",
    "address": "12 avenue des Écoles",
    "father_name": "Jean Mbuyi",
    "father_profession": "Enseignant",
    "mother_name": "Anne Kasa",
    "mother_profession": "Comptable",
    "guardian_name": "Paul Kasa",
    "family_medical_history": "Information familiale communiquée pour le suivi",
}


def test_student_personal_details_round_trip_and_partial_update():
    client, _ = client_for()
    created = client.post("/students", json={
        "first_name": "Ada", "last_name": "Kasa",
        "registration_number": "ED-123", "phone": "12345", **DETAILS,
    })
    assert created.status_code == 201, created.text
    student_id = created.json()["id"]
    assert {key: created.json()[key] for key in DETAILS} == DETAILS

    profile = client.get(f"/students/{student_id}/profile")
    assert profile.status_code == 200, profile.text
    assert {key: profile.json()[key] for key in DETAILS} == DETAILS

    updated = client.put(f"/students/{student_id}", json={
        "first_name": "Ada", "last_name": "Kasa",
        "registration_number": "ED-123", "phone": "12345",
        "address": "Autre adresse", "guardian_name": None,
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["address"] == "Autre adresse"
    assert updated.json()["guardian_name"] is None
    assert updated.json()["father_profession"] == DETAILS["father_profession"]
    assert updated.json()["family_medical_history"] == DETAILS["family_medical_history"]
    assert client.get(f"/students/{student_id}/profile").json()["birth_date"] == DETAILS["birth_date"]


def test_personal_details_csv_preview_and_import():
    client, _ = client_for()
    preview = client.post("/students/import/preview", json={
        "csv_content": "first_name,last_name,registration_number,post_name,birth_date,guardian_name\n"
                       "Ada,Kasa,ED-456,Mbuyi,2012-04-15,Paul Kasa\n"
                       "Jean,Kasa,ED-457,,incorrect,",
    })
    assert preview.status_code == 200, preview.text
    result = preview.json()
    assert result["valid_count"] == 1
    assert result["error_count"] == 1
    committed = client.post("/students/import/commit", json={"preview_id": result["preview_id"]})
    assert committed.status_code == 200, committed.text
    student_id = committed.json()["created"][0]["student_id"]
    profile = client.get(f"/students/{student_id}/profile").json()
    assert profile["post_name"] == "Mbuyi"
    assert profile["birth_date"] == "2012-04-15"
    assert profile["guardian_name"] == "Paul Kasa"


def test_migration_preserves_existing_students():
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE TABLE students (id TEXT PRIMARY KEY, first_name TEXT)")
        connection.execute("INSERT INTO students VALUES ('existing', 'Ada')")
        upgrade(connection)
        upgrade(connection)
        assert connection.execute(
            "SELECT first_name, post_name, family_medical_history FROM students WHERE id = 'existing'"
        ).fetchone() == ("Ada", None, None)
    finally:
        connection.close()
