from app.quality import validate_resource


def observation(unit_code="/min", unit_system="http://unitsofmeasure.org"):
    return {
        "resourceType": "Observation",
        "id": "synthetic-observation-test",
        "status": "final",
        "code": {"coding": [{
            "system": "http://loinc.org", "code": "8867-4", "display": "Heart rate"
        }]},
        "subject": {"reference": "Patient/synthetic-patient-001"},
        "valueQuantity": {
            "value": 72, "unit": "beats/min" if unit_code == "/min" else "mg/dL",
            "system": unit_system, "code": unit_code,
        },
    }


def test_valid_patient_scores_well():
    result = validate_resource({"resourceType": "Patient", "id": "demo-1",
                                "name": [{"family": "Example"}], "gender": "unknown"})
    assert result["valid"] is True and result["score"] >= 90


def test_invalid_gender_is_error():
    result = validate_resource({"resourceType": "Patient", "gender": "not-a-gender"})
    assert result["valid"] is False
    assert any(issue["code"] == "invalid-gender" for issue in result["issues"])


def test_unsupported_resource_is_rejected():
    assert validate_resource({"resourceType": "Medication"})["valid"] is False


def test_configured_heart_rate_with_ucum_per_minute_has_no_unit_warning():
    result = validate_resource(observation())
    assert result["valid"] is True
    assert not any(issue["code"] == "observation-code-unit-mismatch"
                   for issue in result["issues"])
    assert result["dimensions"]["consistency"] == 100


def test_heart_rate_with_mg_per_dl_emits_warning_not_error():
    result = validate_resource(observation(unit_code="mg/dL"))
    issue = next(issue for issue in result["issues"]
                 if issue["code"] == "observation-code-unit-mismatch")
    assert issue["severity"] == "warning"
    assert result["valid"] is True
    assert result["dimensions"]["consistency"] == 80


def test_known_observation_with_missing_unit_code_emits_warning():
    result = validate_resource(observation(unit_code=None))
    assert any(issue["code"] == "observation-code-unit-mismatch"
               and issue["severity"] == "warning" for issue in result["issues"])


def test_unconfigured_observation_code_is_not_guessed():
    resource = observation()
    resource["code"]["coding"][0]["code"] = "unknown-code"
    result = validate_resource(resource)
    assert not any(issue["code"] == "observation-code-unit-mismatch"
                   for issue in result["issues"])
