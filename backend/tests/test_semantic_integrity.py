from app.quality import validate_resource


def patient():
    return {"resourceType": "Patient", "id": "semantic-patient",
            "name": [{"family": "Synthetic"}], "gender": "unknown"}


def observation(**overrides):
    resource = {
        "resourceType": "Observation", "id": "semantic-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/semantic-patient"},
        "valueQuantity": {"value": 72, "unit": "beats/min",
                          "system": "http://unitsofmeasure.org", "code": "/min"},
    }
    resource.update(overrides)
    return resource


def encounter(**overrides):
    resource = {
        "resourceType": "Encounter", "id": "semantic-encounter",
        "status": "finished", "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                                         "code": "AMB"},
        "subject": {"reference": "Patient/semantic-patient"},
        "period": {"start": "2026-12-18T09:00:00Z", "end": "2026-12-18T10:00:00Z"},
    }
    resource.update(overrides)
    return resource


def test_observation_subject_rejects_disallowed_supported_resource_type():
    resource = observation(subject={"reference": "Encounter/semantic-encounter"})
    result = validate_resource(resource, {
        ("Encounter", "semantic-encounter"), ("Patient", "semantic-patient")
    })
    assert result["valid"] is False
    assert any(issue["code"] == "disallowed-reference-target" for issue in result["issues"])


def test_encounter_subject_rejects_disallowed_supported_resource_type():
    resource = encounter(subject={"reference": "Observation/semantic-observation"})
    result = validate_resource(resource, {
        ("Observation", "semantic-observation"), ("Patient", "semantic-patient")
    })
    assert result["valid"] is False
    assert any(issue["code"] == "disallowed-reference-target" for issue in result["issues"])


def test_observation_effective_period_rejects_end_before_start():
    resource = observation(effectivePeriod={
        "start": "2026-12-18T11:00:00Z", "end": "2026-12-18T10:00:00Z"
    })
    result = validate_resource(resource)
    assert result["valid"] is False
    assert any(issue["code"] == "period-end-before-start" for issue in result["issues"])


def test_encounter_period_rejects_end_before_start():
    resource = encounter(period={
        "start": "2026-12-18T11:00:00Z", "end": "2026-12-18T10:00:00Z"
    })
    result = validate_resource(resource)
    assert result["valid"] is False
    assert any(issue["code"] == "period-end-before-start" for issue in result["issues"])


def test_finished_encounter_without_period_end_is_advisory():
    resource = encounter(period={"start": "2026-12-18T09:00:00Z"})
    result = validate_resource(resource)
    assert result["valid"] is True
    assert any(issue["code"] == "finished-encounter-without-end"
               and issue["severity"] == "warning" for issue in result["issues"])


def test_observation_quantity_value_must_be_numeric():
    resource = observation(valueQuantity={
        "value": "seventy-two", "unit": "beats/min",
        "system": "http://unitsofmeasure.org", "code": "/min"
    })
    result = validate_resource(resource)
    assert result["valid"] is False
    assert any(issue["code"] == "non-numeric-observation-quantity"
               for issue in result["issues"])


def test_observation_cannot_have_value_and_data_absent_reason():
    resource = observation(dataAbsentReason={
        "coding": [{"system": "http://terminology.hl7.org/CodeSystem/data-absent-reason",
                    "code": "unknown"}]
    })
    result = validate_resource(resource)
    assert result["valid"] is False
    assert any(issue["code"] == "observation-value-absent-reason-conflict"
               for issue in result["issues"])


def test_patient_birthdate_must_not_be_in_future():
    result = validate_resource({**patient(), "birthDate": "2999-01-01"})
    assert result["valid"] is False
    assert any(issue["code"] == "future-patient-birthdate" for issue in result["issues"])


def test_patient_birthdate_must_be_valid_calendar_date():
    result = validate_resource({**patient(), "birthDate": "2026-02-30"})
    assert result["valid"] is False
    assert any(issue["code"] == "invalid-patient-birthdate" for issue in result["issues"])


def test_patient_birthdate_requires_extended_yyyy_mm_dd_format():
    result = validate_resource({**patient(), "birthDate": "20260101"})
    assert result["valid"] is False
    assert any(issue["code"] == "invalid-patient-birthdate" for issue in result["issues"])
