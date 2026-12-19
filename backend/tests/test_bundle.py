from app.quality import validate_bundle


def patient(resource_id="bundle-patient-001"):
    return {"resourceType": "Patient", "id": resource_id,
            "name": [{"family": "Synthetic"}], "gender": "unknown"}


def observation(resource_id="bundle-observation-001", patient_id="bundle-patient-001"):
    return {
        "resourceType": "Observation", "id": resource_id, "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueQuantity": {"value": 72, "unit": "beats/min",
                          "system": "http://unitsofmeasure.org", "code": "/min"},
    }


def collection(*resources):
    return {"resourceType": "Bundle", "type": "collection",
            "entry": [{"resource": resource} for resource in resources]}


def test_bundle_resolves_references_between_entries_in_either_order():
    result = validate_bundle(collection(observation(), patient()))
    assert result["valid"] is True
    assert len(result["entries"]) == 2
    assert result["issues"] == []


def test_bundle_resolves_references_to_previously_ingested_resources():
    result = validate_bundle(collection(observation()), {("Patient", "bundle-patient-001")})
    assert result["valid"] is True


def test_bundle_reports_unresolved_reference():
    result = validate_bundle(collection(observation(patient_id="missing-patient")))
    assert result["valid"] is False
    assert any(issue["code"] == "unresolved-reference" for issue in result["issues"])


def test_bundle_rejects_duplicate_ids():
    result = validate_bundle(collection(patient("duplicate-id"), observation(resource_id="duplicate-id")) )
    assert result["valid"] is False
    assert any(issue["code"] == "duplicate-bundle-resource-id" for issue in result["issues"])


def test_bundle_rejects_transaction_semantics():
    result = validate_bundle({"resourceType": "Bundle", "type": "transaction", "entry": []})
    assert result["valid"] is False
    assert result["issues"][0]["code"] == "unsupported-bundle-type"


def test_bundle_rejects_entry_without_resource_object():
    result = validate_bundle({"resourceType": "Bundle", "type": "collection",
                              "entry": [{"fullUrl": "urn:uuid:demo"}]})
    assert result["valid"] is False
    assert result["issues"][0]["code"] == "invalid-bundle-entry"
