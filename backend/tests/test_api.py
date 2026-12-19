def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["fhir_version"] == "R4"


def test_validate_endpoint(client):
    r = client.post("/api/v1/validate", json={
        "resourceType": "Patient", "name": [{"family": "Synthetic"}],
        "gender": "unknown",
    })
    assert r.status_code == 200 and r.json()["valid"] is True


def test_validate_observation_unit_mismatch_is_advisory(client):
    payload = {
        "resourceType": "Observation", "id": "synthetic-observation-api-001",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/synthetic-patient-001"},
        "valueQuantity": {"value": 72, "unit": "mg/dL",
                          "system": "http://unitsofmeasure.org", "code": "mg/dL"},
    }
    response = client.post("/api/v1/validate", json=payload)
    assert response.status_code == 200
    result = response.json()
    assert result["valid"] is True
    assert any(issue["code"] == "observation-code-unit-mismatch"
               and issue["severity"] == "warning" for issue in result["issues"])


def test_ingest_and_metrics(client):
    payload = {"resourceType": "Patient", "id": "synthetic-001",
               "name": [{"family": "Sample"}], "gender": "unknown"}
    assert client.post("/api/v1/resources", json=payload).status_code == 201
    assert client.get("/api/v1/resources").json()[0]["id"] == "synthetic-001"
    assert client.get("/api/v1/metrics").json()["resources"] == 1


def test_duplicate_resource_conflicts(client):
    payload = {"resourceType": "Patient", "id": "synthetic-dup",
               "name": [{"family": "Sample"}], "gender": "unknown"}
    client.post("/api/v1/resources", json=payload)
    assert client.post("/api/v1/resources", json=payload).status_code == 409
