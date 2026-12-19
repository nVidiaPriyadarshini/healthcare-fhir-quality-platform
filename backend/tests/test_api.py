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
    patient = {"resourceType": "Patient", "id": "synthetic-patient-001",
               "name": [{"family": "Synthetic"}], "gender": "unknown"}
    assert client.post("/api/v1/resources", json=patient).status_code == 201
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



def test_ingest_rejects_unresolved_subject_reference(client):
    observation = {
        "resourceType": "Observation", "id": "synthetic-orphan-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/not-ingested"},
        "valueQuantity": {"value": 72, "unit": "beats/min",
                          "system": "http://unitsofmeasure.org", "code": "/min"},
    }
    response = client.post("/api/v1/resources", json=observation)
    assert response.status_code == 422
    assert any(issue["code"] == "unresolved-reference"
               for issue in response.json()["detail"]["issues"])


def test_ingest_accepts_observation_after_referenced_patient(client):
    patient = {"resourceType": "Patient", "id": "synthetic-linked-patient",
               "name": [{"family": "Synthetic"}], "gender": "unknown"}
    assert client.post("/api/v1/resources", json=patient).status_code == 201
    observation = {
        "resourceType": "Observation", "id": "synthetic-linked-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/synthetic-linked-patient"},
        "valueQuantity": {"value": 72, "unit": "beats/min",
                          "system": "http://unitsofmeasure.org", "code": "/min"},
    }
    response = client.post("/api/v1/resources", json=observation)
    assert response.status_code == 201
