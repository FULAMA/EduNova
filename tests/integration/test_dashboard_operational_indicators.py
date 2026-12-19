from datetime import date, timedelta

from tests.integration.test_academic_structures_http import client_for


def test_dashboard_combines_enrollment_and_due_balances():
    client, _ = client_for()
    assigned = client.post("/students", json={"first_name": "Ada", "last_name": "Diallo"})
    unassigned = client.post("/students", json={"first_name": "Paul", "last_name": "Kone"})
    assert assigned.status_code == unassigned.status_code == 201

    today = date.today()
    year = client.post("/academic-years", json={
        "label": f"{today.year}-{today.year + 1}",
        "start_date": (today - timedelta(days=30)).isoformat(),
        "end_date": (today + timedelta(days=30)).isoformat(),
    })
    assert year.status_code == 201, year.text
    year_id = year.json()["id"]
    assert client.post(f"/academic-years/{year_id}/activate").status_code == 200
    classroom = client.post("/classes", json={"name": "Classe A"})
    assert classroom.status_code == 201, classroom.text
    class_id = classroom.json()["id"]

    enrollment = client.post("/enrollments", json={
        "student_id": assigned.json()["id"],
        "academic_year_id": year_id,
        "academic_class_id": class_id,
    })
    assert enrollment.status_code == 201, enrollment.text

    charge = client.post("/billing/charges", json={
        "student_id": assigned.json()["id"],
        "description": "Scolarité échue",
        "amount": "100.00",
        "currency": "USD",
        "due_date": (today - timedelta(days=1)).isoformat(),
    })
    assert charge.status_code == 201, charge.text
    payment = client.post("/billing/payments", json={
        "charge_id": charge.json()["id"],
        "amount": "25.00",
        "currency": "USD",
        "idempotency_key": "dashboard-functional-payment",
    })
    assert payment.status_code == 200, payment.text
    future = client.post("/billing/charges", json={
        "student_id": unassigned.json()["id"],
        "description": "Frais à venir",
        "amount": "200.00",
        "currency": "CDF",
        "due_date": (today + timedelta(days=1)).isoformat(),
    })
    assert future.status_code == 201, future.text

    response = client.get("/dashboard/direction")
    assert response.status_code == 200, response.text
    dashboard = response.json()
    assert dashboard["active_students"] == 2
    assert dashboard["headcount_by_class"][0]["active_students"] == 1
    assert dashboard["insights"]["unassigned_students"] == 1
    assert dashboard["insights"]["multiple_class_students"] == 0
    assert dashboard["insights"]["overdue_charges"] == 1
    assert dashboard["insights"]["overdue_amounts"] == [{"currency": "USD", "amount": "75.00"}]
    assert dashboard["insights"]["reference_year_status"] == "ACTIVE"
    assert dashboard["insights"]["reference_year_in_progress"] is True


def test_dashboard_without_reference_year_marks_assignment_indicators_unavailable():
    client, _ = client_for()
    created = client.post("/students", json={"first_name": "Ada", "last_name": "Diallo"})
    assert created.status_code == 201
    response = client.get("/dashboard/direction")
    assert response.status_code == 200, response.text
    dashboard = response.json()
    assert dashboard["active_students"] == 1
    assert dashboard["academic_year_label"] is None
    assert dashboard["insights"]["unassigned_students"] is None
    assert dashboard["insights"]["overdue_charges"] == 0
