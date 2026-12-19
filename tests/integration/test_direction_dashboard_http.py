from tests.integration.test_academic_structures_http import client_for


def test_direction_dashboard_with_initialized_database():
    client, _ = client_for()
    response = client.get("/dashboard/direction")
    assert response.status_code == 200, response.text
    assert response.json()["active_students"] == 0
    assert response.json()["headcount_by_class"] == []

    created = client.post("/students", json={"first_name": "Ada", "last_name": "Diallo"})
    assert created.status_code == 201, created.text
    updated = client.get("/dashboard/direction")
    assert updated.status_code == 200, updated.text
    assert updated.json()["active_students"] == 1
