from tests.integration.test_academic_structures_http import client_for


def test_custom_module_api_creates_and_links_class():
    client, _ = client_for()
    class_response = client.post("/classes", json={"name": "Classe de test"})
    assert class_response.status_code == 201, class_response.text
    class_id = class_response.json()["id"]

    proposal = client.post("/api/v1/custom-modules/propose",
                           json={"request": "Créer un module de suivi avec les classes"})
    assert proposal.status_code == 200, proposal.text
    definition = proposal.json()
    created = client.post("/api/v1/custom-modules", json=definition)
    assert created.status_code == 201, created.text
    module_id = created.json()["id"]
    relation = next(f["key"] for f in definition["fields"] if f["target"] == "classes")

    record = client.post(f"/api/v1/custom-modules/{module_id}/records",
                         json={"values": {"nom": "Suivi A", relation: class_id}})
    assert record.status_code == 201, record.text
    assert record.json()["links"][0]["label"] == "Classe de test"
    links = client.get("/api/v1/custom-modules/links", params={"target": "classes", "record_id": class_id})
    assert links.status_code == 200, links.text
    assert links.json()["items"][0]["record_id"] == record.json()["id"]
    assert client.get(f"/api/v1/custom-modules/{module_id}/records").json()["items"][0]["id"] == record.json()["id"]
