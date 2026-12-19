from app import quality
from app.quality import validate_resource


def observation(code="8867-4", system="http://loinc.org", quantity=None):
    return {
        "resourceType": "Observation",
        "id": "terminology-observation",
        "status": "final",
        "code": {"coding": [{"system": system, "code": code}]},
        "subject": {"reference": "Patient/terminology-patient"},
        "valueQuantity": quantity or {
            "value": 72, "unit": "beats/min",
            "system": "http://unitsofmeasure.org", "code": "/min",
        },
    }


def issue_codes(result):
    return {issue["code"] for issue in result["issues"]}


def test_registered_loinc_code_and_ucum_unit_have_no_terminology_warnings():
    result = validate_resource(observation())
    assert result["valid"] is True
    assert "unknown-observation-code" not in issue_codes(result)
    assert "unknown-observation-code-system" not in issue_codes(result)
    assert "observation-code-unit-mismatch" not in issue_codes(result)


def test_known_loinc_system_with_unregistered_code_is_advisory():
    result = validate_resource(observation(code="99999-9"))
    assert result["valid"] is True
    assert "unknown-observation-code" in issue_codes(result)


def test_unregistered_code_system_is_advisory():
    result = validate_resource(observation(
        code="heart-rate", system="https://example.org/codes"
    ))
    assert result["valid"] is True
    assert "unknown-observation-code-system" in issue_codes(result)


def test_incomplete_coding_is_advisory():
    resource = observation()
    resource["code"] = {"coding": [{"code": "8867-4"}]}
    result = validate_resource(resource)
    assert result["valid"] is True
    assert "incomplete-observation-coding" in issue_codes(result)


def test_known_code_with_incompatible_ucum_unit_is_advisory():
    result = validate_resource(observation(quantity={
        "value": 72, "unit": "mg/dL",
        "system": "http://unitsofmeasure.org", "code": "mg/dL",
    }))
    assert result["valid"] is True
    assert "observation-code-unit-mismatch" in issue_codes(result)


def test_registry_can_be_extended_without_changing_validation_flow(monkeypatch):
    key = ("https://example.org/loinc-extension", "demo-1")
    monkeypatch.setitem(
        quality.OBSERVATION_TERMINOLOGY_REGISTRY,
        key,
        {"display": "Synthetic demo code", "ucum_unit": "/min"},
    )
    monkeypatch.setattr(
        quality, "KNOWN_OBSERVATION_CODE_SYSTEMS",
        quality.KNOWN_OBSERVATION_CODE_SYSTEMS | {key[0]},
    )
    result = validate_resource(observation(code=key[1], system=key[0]))
    assert result["valid"] is True
    assert "unknown-observation-code" not in issue_codes(result)
    assert "unknown-observation-code-system" not in issue_codes(result)
