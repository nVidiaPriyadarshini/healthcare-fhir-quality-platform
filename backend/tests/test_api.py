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


def test_validate_bundle_endpoint_resolves_forward_reference(client):
    payload = {
        "resourceType": "Bundle", "type": "collection",
        "entry": [
            {"resource": {
                "resourceType": "Observation", "id": "bundle-validate-observation",
                "status": "final",
                "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
                "subject": {"reference": "Patient/bundle-validate-patient"},
                "valueQuantity": {"value": 72, "unit": "beats/min",
                                  "system": "http://unitsofmeasure.org", "code": "/min"},
            }},
            {"resource": {"resourceType": "Patient", "id": "bundle-validate-patient",
                          "name": [{"family": "Synthetic"}], "gender": "unknown"}},
        ],
    }
    response = client.post("/api/v1/validate-bundle", json=payload)
    assert response.status_code == 200
    assert response.json()["valid"] is True
    assert client.get("/api/v1/metrics").json()["validation_runs"] == 2


def test_bundle_ingestion_persists_all_resources_together(client):
    payload = {
        "resourceType": "Bundle", "type": "collection",
        "entry": [
            {"resource": {"resourceType": "Patient", "id": "bundle-ingest-patient",
                          "name": [{"family": "Synthetic"}], "gender": "unknown"}},
            {"resource": {
                "resourceType": "Observation", "id": "bundle-ingest-observation",
                "status": "final",
                "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
                "subject": {"reference": "Patient/bundle-ingest-patient"},
                "valueQuantity": {"value": 72, "unit": "beats/min",
                                  "system": "http://unitsofmeasure.org", "code": "/min"},
            }},
        ],
    }
    response = client.post("/api/v1/bundles", json=payload)
    assert response.status_code == 201
    assert response.json()["resource_count"] == 2
    assert client.get("/api/v1/metrics").json()["resources"] == 2


def test_bundle_ingestion_is_all_or_nothing_when_one_entry_is_invalid(client):
    payload = {
        "resourceType": "Bundle", "type": "collection",
        "entry": [
            {"resource": {"resourceType": "Patient", "id": "bundle-atomic-patient",
                          "name": [{"family": "Synthetic"}], "gender": "unknown"}},
            {"resource": {
                "resourceType": "Observation", "id": "bundle-atomic-observation",
                "status": "final",
                "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
                "subject": {"reference": "Patient/not-in-bundle"},
                "valueQuantity": {"value": 72, "unit": "beats/min",
                                  "system": "http://unitsofmeasure.org", "code": "/min"},
            }},
        ],
    }
    response = client.post("/api/v1/bundles", json=payload)
    assert response.status_code == 422
    assert client.get("/api/v1/metrics").json()["resources"] == 0


def test_bundle_ingestion_rejects_ids_already_in_database(client):
    patient = {"resourceType": "Patient", "id": "bundle-existing-patient",
               "name": [{"family": "Synthetic"}], "gender": "unknown"}
    assert client.post("/api/v1/resources", json=patient).status_code == 201
    response = client.post("/api/v1/bundles", json={
        "resourceType": "Bundle", "type": "collection",
        "entry": [{"resource": patient}],
    })
    assert response.status_code == 409


def test_bundle_validation_reports_resource_specific_reference_policy(client):
    payload = {
        "resourceType": "Bundle", "type": "collection",
        "entry": [
            {"resource": {"resourceType": "Patient", "id": "policy-patient",
                          "name": [{"family": "Synthetic"}], "gender": "unknown"}},
            {"resource": {
                "resourceType": "Observation", "id": "policy-observation",
                "status": "final",
                "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
                "subject": {"reference": "Encounter/policy-encounter"},
                "valueQuantity": {"value": 72, "unit": "beats/min",
                                  "system": "http://unitsofmeasure.org", "code": "/min"},
            }},
            {"resource": {"resourceType": "Encounter", "id": "policy-encounter",
                          "status": "finished", "class": {"code": "AMB"},
                          "subject": {"reference": "Patient/policy-patient"},
                          "period": {"start": "2026-12-18T11:00:00Z",
                                     "end": "2026-12-18T10:00:00Z"}}},
        ],
    }
    response = client.post("/api/v1/validate-bundle", json=payload)
    assert response.status_code == 200
    result = response.json()
    assert result["valid"] is False
    codes = {issue["code"] for issue in result["issues"]}
    assert "disallowed-reference-target" in codes
    assert "period-end-before-start" in codes



def test_validate_endpoint_accepts_named_rule_profile(client):
    response = client.post("/api/v1/validate?profile=structural", json={
        "resourceType": "Observation", "id": "profile-api-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "99999-9"}]},
        "subject": {"reference": "Patient/not-present"},
        "valueQuantity": {"value": 72, "unit": "mg/dL",
                          "system": "http://unitsofmeasure.org", "code": "mg/dL"},
    })
    assert response.status_code == 200
    result = response.json()
    assert result["profile"]["name"] == "structural"
    assert any(issue["code"] == "unresolved-reference" for issue in result["issues"])
    assert not any(issue["code"] == "unknown-observation-code" for issue in result["issues"])


def test_validate_endpoint_rejects_unknown_profile(client):
    response = client.post("/api/v1/validate?profile=does-not-exist", json={
        "resourceType": "Patient", "name": [{"family": "Synthetic"}],
        "gender": "unknown",
    })
    assert response.status_code == 400

def test_compare_profiles_endpoint_returns_diagnostic_and_score_differences(client):
    payload = {
        "resourceType": "Patient", "id": "api-comparison-patient",
        "name": [{"family": "Synthetic"}], "gender": "unknown",
        "birthDate": "2099-01-01",
    }
    response = client.post(
        "/api/v1/compare-profiles?baseline_profile=structural&comparison_profile=default",
        json=payload,
    )
    assert response.status_code == 200
    result = response.json()
    assert result["baseline"]["profile"]["name"] == "structural"
    assert result["comparison"]["profile"]["name"] == "default"
    assert any(issue["code"] == "future-patient-birthdate"
               for issue in result["diagnostic_changes"]["added"])
    assert result["score_comparison"]["delta"] == (
        result["comparison"]["score"] - result["baseline"]["score"]
    )


def test_compare_profiles_endpoint_rejects_unknown_or_identical_profiles(client):
    payload = {"resourceType": "Patient", "gender": "unknown"}
    unknown = client.post(
        "/api/v1/compare-profiles?baseline_profile=unknown&comparison_profile=default",
        json=payload,
    )
    identical = client.post(
        "/api/v1/compare-profiles?baseline_profile=default&comparison_profile=default",
        json=payload,
    )
    assert unknown.status_code == 400
    assert identical.status_code == 400



def test_rule_governance_endpoint_exposes_versioned_effective_rules(client, monkeypatch):
    monkeypatch.setenv(
        "FHIR_RULE_OVERRIDES",
        '{"future-patient-birthdate":{"enabled":false}}',
    )
    response = client.get("/api/v1/rules")
    assert response.status_code == 200
    result = response.json()
    assert result["configuration_version"] == "1.0.0"
    assert result["catalog_version"] == "1.0.0"
    rule = next(item for item in result["rules"]
                if item["code"] == "future-patient-birthdate")
    assert rule["enabled"] is False


def test_rule_governance_endpoint_reports_invalid_operator_configuration(client, monkeypatch):
    monkeypatch.setenv("FHIR_RULE_OVERRIDES", "not-json")
    response = client.get("/api/v1/rules")
    assert response.status_code == 500
    assert "FHIR_RULE_OVERRIDES" in response.json()["detail"]


def test_regression_corpus_endpoint_lists_versioned_synthetic_resources(client):
    response = client.get("/api/v1/regression/corpus")
    assert response.status_code == 200
    result = response.json()
    assert result["corpus_version"] == "1.0.0"
    assert result["resource_count"] == 4
    assert all(item["id"].startswith("regression-") for item in result["resources"])


def test_validation_regression_endpoint_returns_impact_report(client):
    response = client.post(
        "/api/v1/regression?baseline_profile=structural&comparison_profile=default",
        json={},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["resource_count"] == 4
    assert "introduced_errors" in result["impact"]
    assert "resolved_errors" in result["impact"]
    assert result["summary"]["regression_detected"] is True


def test_validation_regression_endpoint_rejects_identical_profiles(client):
    response = client.post(
        "/api/v1/regression?baseline_profile=default&comparison_profile=default",
        json={},
    )
    assert response.status_code == 400


def test_validation_regression_endpoint_rejects_malformed_resources(client):
    response = client.post(
        "/api/v1/regression?baseline_profile=structural&comparison_profile=default",
        json={"resources": []},
    )
    assert response.status_code == 400
