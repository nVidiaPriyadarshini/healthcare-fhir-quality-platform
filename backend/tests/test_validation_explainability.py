from app.quality import DIAGNOSTIC_CATALOG, DIAGNOSTIC_CATALOG_VERSION, validate_bundle, validate_resource


def test_catalog_entries_have_unique_stable_ids_and_complete_guidance():
    assert DIAGNOSTIC_CATALOG_VERSION == "1.0.0"
    assert len({v["rule_id"] for v in DIAGNOSTIC_CATALOG.values()}) == len(DIAGNOSTIC_CATALOG)
    for item in DIAGNOSTIC_CATALOG.values():
        assert item["rule_id"].startswith("FHIRQ-")
        assert item["category"] in {"core", "references", "semantics", "terminology", "bundle"}
        assert item["explanation"].strip() and item["remediation"].strip()


def test_resource_issue_adds_metadata_and_preserves_legacy_fields():
    result = validate_resource({"resourceType": "Patient", "gender": "not-a-code"})
    issue = next(x for x in result["issues"] if x["code"] == "invalid-gender")
    assert issue["severity"] == "error" and issue["message"] == "Invalid Patient.gender code"
    assert issue["rule_id"] == DIAGNOSTIC_CATALOG["invalid-gender"]["rule_id"]
    assert issue["rule_version"] == DIAGNOSTIC_CATALOG_VERSION
    assert issue["profile_name"] == "default" and issue["profile_version"] == "1.0.0"
    assert "Patient.gender" in issue["explanation"] and issue["remediation"]


def test_representative_resource_diagnostics_are_all_catalogued():
    samples = [
        {"resourceType": "Patient", "gender": "invalid", "birthDate": "2099-99-99"},
        {"resourceType": "Observation", "status": "bad", "code": {"coding": [{"system": "http://loinc.org", "code": "99999-9"}]}, "subject": {"reference": "Encounter/x"}, "valueQuantity": {"value": "72", "code": "mg/dL"}, "dataAbsentReason": {"text": "missing"}},
        {"resourceType": "Encounter", "status": "finished", "subject": {"reference": "Patient/missing"}, "period": {"start": "2026-12-20", "end": "2026-12-19"}},
        {"resourceType": "Other"},
    ]
    for resource in samples:
        result = validate_resource(resource, set())
        for issue in result["issues"]:
            assert issue["code"] in DIAGNOSTIC_CATALOG
            assert {"rule_id", "category", "rule_version", "profile_name", "profile_version", "explanation", "remediation"}.issubset(issue)


def test_bundle_and_entry_diagnostics_include_explainability():
    invalid = validate_bundle({"resourceType": "Bundle", "type": "transaction", "entry": []})
    assert invalid["issues"][0]["rule_id"] == DIAGNOSTIC_CATALOG["unsupported-bundle-type"]["rule_id"]
    result = validate_bundle({"resourceType": "Bundle", "type": "collection", "entry": [{"resource": None}]})
    issue = result["entries"][0]["issues"][0]
    assert issue["code"] == "invalid-bundle-entry" and issue["rule_version"] == DIAGNOSTIC_CATALOG_VERSION
    assert result["issues"][0]["rule_id"] == issue["rule_id"]


def test_bundle_duplicate_id_diagnostic_is_explained():
    patient = {"resourceType": "Patient", "id": "same", "name": [{"family": "Synthetic"}], "gender": "unknown"}
    result = validate_bundle({"resourceType": "Bundle", "type": "collection", "entry": [{"resource": patient}, {"resource": patient}]})
    issue = next(x for x in result["entries"][1]["issues"] if x["code"] == "duplicate-bundle-resource-id")
    assert issue["rule_id"] == DIAGNOSTIC_CATALOG["duplicate-bundle-resource-id"]["rule_id"] and issue["remediation"]
