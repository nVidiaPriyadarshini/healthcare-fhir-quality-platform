from app.quality import get_validation_profile, validate_bundle, validate_resource


def patient():
    return {
        "resourceType": "Patient", "id": "profile-patient",
        "name": [{"family": "Synthetic"}], "gender": "unknown",
        "birthDate": "2099-01-01",
    }


def observation():
    return {
        "resourceType": "Observation", "id": "profile-observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "99999-9"}]},
        "subject": {"reference": "Patient/missing-profile-patient"},
        "valueQuantity": {
            "value": 72, "unit": "mg/dL",
            "system": "http://unitsofmeasure.org", "code": "mg/dL",
        },
    }


def codes(result):
    return {issue["code"] for issue in result["issues"]}


def test_default_profile_preserves_full_existing_rule_set():
    result = validate_resource(observation() | {"code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]}}, set())
    assert result["profile"] == {
        "name": "default",
        "version": "1.0.0",
        "description": "Complete starter checks: core, references, semantics, and terminology.",
        "categories": ["core", "references", "semantics", "terminology"],
    }
    assert {
        "observation-code-unit-mismatch", "unresolved-reference",
    }.issubset(codes(result))


def test_structural_profile_skips_semantic_and_terminology_diagnostics():
    result = validate_resource(observation(), set(), profile="structural")
    assert result["valid"] is False
    assert "unresolved-reference" in codes(result)
    assert "unknown-observation-code" not in codes(result)
    assert "observation-code-unit-mismatch" not in codes(result)


def test_semantic_profile_runs_semantics_but_not_terminology():
    result = validate_resource(patient(), profile="semantic")
    assert result["profile"]["name"] == "semantic"
    assert result["profile"]["version"] == "1.0.0"
    assert "future-patient-birthdate" in codes(result)


def test_unknown_profile_is_rejected():
    try:
        validate_resource(patient(), profile="not-a-profile")
    except ValueError as exc:
        assert "Unknown validation profile" in str(exc)
    else:
        raise AssertionError("Unknown profile should raise ValueError")


def test_profile_catalog_returns_defensive_metadata():
    profile = get_validation_profile("structural")
    assert profile["categories"] == ["core", "references"]
    profile["categories"].clear()
    assert get_validation_profile("structural")["categories"] == ["core", "references"]


def test_bundle_propagates_selected_profile_to_every_entry():
    bundle = {
        "resourceType": "Bundle", "type": "collection",
        "entry": [{"resource": observation()}],
    }
    result = validate_bundle(bundle, set(), profile="structural")
    assert result["profile"]["name"] == "structural"
    assert result["entries"][0]["profile"]["name"] == "structural"
    assert "unknown-observation-code" not in codes(result["entries"][0])
