import json

import pytest

from app.quality import get_rule_configuration, validate_resource


def patient_with_future_birthdate():
    return {
        "resourceType": "Patient",
        "id": "governance-patient",
        "name": [{"family": "Synthetic"}],
        "gender": "unknown",
        "birthDate": "2099-01-01",
    }


def observation_with_unit_mismatch():
    return {
        "resourceType": "Observation",
        "id": "governance-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/governance-patient"},
        "valueQuantity": {
            "value": 72,
            "unit": "mg/dL",
            "system": "http://unitsofmeasure.org",
            "code": "mg/dL",
        },
    }


def issue_codes(result):
    return {issue["code"] for issue in result["issues"]}


def test_rule_catalog_is_versioned_and_defaults_are_enabled():
    config = get_rule_configuration("{}")
    assert config["configuration_version"] == "1.0.0"
    assert config["catalog_version"] == "1.0.0"
    assert config["override_count"] == 0
    rule = next(item for item in config["rules"] if item["code"] == "future-patient-birthdate")
    assert rule["enabled"] is True
    assert rule["severity_override"] is None


def test_disabled_rule_is_removed_before_validity_and_scoring(monkeypatch):
    monkeypatch.setenv(
        "FHIR_RULE_OVERRIDES",
        json.dumps({"future-patient-birthdate": {"enabled": False}}),
    )
    result = validate_resource(patient_with_future_birthdate())
    assert result["valid"] is True
    assert "future-patient-birthdate" not in issue_codes(result)


def test_severity_override_changes_validation_outcome(monkeypatch):
    monkeypatch.setenv(
        "FHIR_RULE_OVERRIDES",
        json.dumps({"observation-code-unit-mismatch": {"severity": "error"}}),
    )
    result = validate_resource(observation_with_unit_mismatch(), {
        ("Patient", "governance-patient"),
    })
    issue = next(item for item in result["issues"]
                 if item["code"] == "observation-code-unit-mismatch")
    assert issue["severity"] == "error"
    assert result["valid"] is False


@pytest.mark.parametrize("raw", [
    "not-json",
    "[]",
    '{"not-a-real-rule":{"enabled":false}}',
    '{"future-patient-birthdate":{"enabled":"no"}}',
    '{"future-patient-birthdate":{"severity":"critical"}}',
    '{"future-patient-birthdate":{"unexpected":true}}',
    '{"unsupported-resource":{"enabled":false}}',
    '{"missing-resource-id":{"severity":"warning"}}',
])
def test_invalid_rule_overrides_are_rejected(raw):
    with pytest.raises(ValueError):
        get_rule_configuration(raw)


def test_rule_configuration_does_not_mutate_catalog():
    first = get_rule_configuration('{"future-patient-birthdate":{"enabled":false}}')
    second = get_rule_configuration("{}")
    assert next(r for r in first["rules"] if r["code"] == "future-patient-birthdate")["enabled"] is False
    assert next(r for r in second["rules"] if r["code"] == "future-patient-birthdate")["enabled"] is True
