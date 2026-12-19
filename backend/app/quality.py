from typing import Any

SUPPORTED_TYPES = {"Patient", "Observation", "Encounter"}
UCUM_SYSTEM = "http://unitsofmeasure.org"

# Reviewed starter mappings: (coding system URI, code) -> expected UCUM code.
# Extend this registry only with terminology/domain review.
OBSERVATION_CODE_UNIT_RULES: dict[tuple[str, str], str] = {
    ("http://loinc.org", "8867-4"): "/min",  # Heart rate
}


def _observation_unit_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    code_concept = resource.get("code")
    quantity = resource.get("valueQuantity")
    if not isinstance(code_concept, dict) or not isinstance(quantity, dict):
        return []

    expected_units = {
        OBSERVATION_CODE_UNIT_RULES[(coding.get("system"), coding.get("code"))]
        for coding in code_concept.get("coding", [])
        if isinstance(coding, dict)
        and (coding.get("system"), coding.get("code")) in OBSERVATION_CODE_UNIT_RULES
    }
    if len(expected_units) != 1:
        return []

    expected = next(iter(expected_units))
    actual_code, actual_system = quantity.get("code"), quantity.get("system")
    if actual_code == expected and actual_system == UCUM_SYSTEM:
        return []

    return [{
        "severity": "warning",
        "code": "observation-code-unit-mismatch",
        "message": (
            f"Observation code expects UCUM {expected} ({UCUM_SYSTEM}); "
            f"valueQuantity supplies {actual_code or 'missing code'} "
            f"({actual_system or 'missing system'}). Review source data; "
            "the platform does not convert or modify values."
        ),
    }]


def _reference_issues(resource: dict[str, Any], available_references: set[tuple[str, str]]) -> list[dict[str, str]]:
    """Resolve supported local subject references against known resources."""
    subject = resource.get("subject")
    if not isinstance(subject, dict):
        return []
    reference = subject.get("reference")
    if not isinstance(reference, str) or not reference:
        return []
    # External/canonical and URN references require a resolver and are not guessed.
    if reference.startswith(("http://", "https://", "urn:")):
        return []
    parts = reference.split("/")
    if len(parts) != 2 or not all(parts):
        return [{"severity": "error", "code": "invalid-local-reference",
                 "message": f"Unsupported local subject reference format: {reference}"}]
    target_type, target_id = parts
    if target_type not in SUPPORTED_TYPES:
        return [{"severity": "error", "code": "unsupported-reference-target",
                 "message": f"Reference target type {target_type} is not supported by this platform"}]
    if (target_type, target_id) not in available_references:
        return [{"severity": "error", "code": "unresolved-reference",
                 "message": f"Subject reference {reference} does not match an available resource"}]
    return []


def validate_resource(
    resource: dict[str, Any],
    available_references: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    issues = []
    kind = resource.get("resourceType")
    if kind not in SUPPORTED_TYPES:
        issues.append({"severity": "error", "code": "unsupported-resource",
                       "message": "resourceType must be Patient, Observation, or Encounter"})
        return {"valid": False, "score": 0, "issues": issues,
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100}}

    required = {"Patient": ["name", "gender"],
                "Observation": ["status", "code", "subject"],
                "Encounter": ["status", "class", "subject"]}[kind]
    missing = [field for field in required if not resource.get(field)]
    for field in missing:
        issues.append({"severity": "warning", "code": "missing-required-data",
                       "message": f"Missing recommended field: {field}"})

    if kind == "Patient" and resource.get("gender") not in {
        None, "male", "female", "other", "unknown"
    }:
        issues.append({"severity": "error", "code": "invalid-gender",
                       "message": "Invalid Patient.gender code"})
    if kind == "Observation":
        if resource.get("status") not in {
            "registered", "preliminary", "final", "amended", "corrected",
            "cancelled", "entered-in-error", "unknown"
        }:
            issues.append({"severity": "error", "code": "invalid-observation-status",
                           "message": "Invalid Observation.status code"})
        issues.extend(_observation_unit_issues(resource))
    if kind == "Encounter" and resource.get("status") not in {
        "planned", "in-progress", "onleave", "finished", "cancelled", "entered-in-error"
    }:
        issues.append({"severity": "error", "code": "invalid-encounter-status",
                       "message": "Invalid Encounter.status code"})

    ref = resource.get("subject")
    if ref is not None and (
        not isinstance(ref, dict) or not isinstance(ref.get("reference"), str)
    ):
        issues.append({"severity": "error", "code": "invalid-reference",
                       "message": "subject must contain a reference string"})

    if available_references is not None:
        issues.extend(_reference_issues(resource, available_references))

    errors = sum(issue["severity"] == "error" for issue in issues)
    warnings = sum(issue["severity"] == "warning" for issue in issues)
    completeness = round(100 * (len(required) - len(missing)) / len(required))
    validity = max(0, 100 - errors * 25)
    consistency = 100
    if any(issue["code"] in {"invalid-reference", "invalid-local-reference",
                             "unsupported-reference-target", "unresolved-reference"}
           for issue in issues):
        consistency = 50
    elif any(issue["code"] == "observation-code-unit-mismatch" for issue in issues):
        consistency = 80
    score = max(0, round(completeness * 0.3 + validity * 0.5 + consistency * 0.2)
                - warnings * 2)
    return {"valid": errors == 0, "score": score, "issues": issues,
            "dimensions": {"completeness": completeness, "validity": validity,
                           "consistency": consistency, "uniqueness": 100}}


def validate_bundle(
    bundle: dict[str, Any],
    available_references: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Validate a bounded FHIR collection Bundle against persisted and bundled resources."""
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        issue = {"severity": "error", "code": "invalid-bundle",
                 "message": "Payload resourceType must be Bundle"}
        return {"valid": False, "score": 0, "issues": [issue], "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100}}
    if bundle.get("type") != "collection":
        issue = {"severity": "error", "code": "unsupported-bundle-type",
                 "message": "Only Bundle.type=collection is supported; transaction and batch semantics are not implemented"}
        return {"valid": False, "score": 0, "issues": [issue], "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100}}
    raw_entries = bundle.get("entry")
    if not isinstance(raw_entries, list) or not raw_entries:
        issue = {"severity": "error", "code": "empty-bundle",
                 "message": "Bundle.entry must be a non-empty array"}
        return {"valid": False, "score": 0, "issues": [issue], "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100}}

    entries = []
    bundle_references = set(available_references or set())
    seen_ids: set[str] = set()
    duplicate_indexes: set[int] = set()
    for index, entry in enumerate(raw_entries):
        resource = entry.get("resource") if isinstance(entry, dict) else None
        if not isinstance(resource, dict):
            entries.append({"index": index, "resourceType": None, "id": None,
                            "resource": None})
            continue
        resource_type, resource_id = resource.get("resourceType"), resource.get("id")
        entries.append({"index": index, "resourceType": resource_type, "id": resource_id,
                        "resource": resource})
        if resource_type in SUPPORTED_TYPES and isinstance(resource_id, str) and resource_id:
            bundle_references.add((resource_type, resource_id))
        if isinstance(resource_id, str) and resource_id:
            if resource_id in seen_ids:
                duplicate_indexes.add(index)
            seen_ids.add(resource_id)

    entry_results = []
    all_issues = []
    scores = []
    dimension_values = {"completeness": [], "validity": [], "consistency": [], "uniqueness": []}
    for entry in entries:
        index, resource = entry["index"], entry["resource"]
        if resource is None:
            result = {"valid": False, "score": 0,
                      "issues": [{"severity": "error", "code": "invalid-bundle-entry",
                                  "message": "Each Bundle.entry must contain a resource object"}],
                      "dimensions": {"completeness": 0, "validity": 0,
                                     "consistency": 0, "uniqueness": 100}}
        else:
            result = validate_resource(resource, bundle_references)
            if not isinstance(resource.get("id"), str) or not resource.get("id"):
                result["issues"].append({"severity": "error", "code": "missing-resource-id",
                                         "message": "Each bundled resource must have a non-empty id"})
            if index in duplicate_indexes:
                result["issues"].append({"severity": "error", "code": "duplicate-bundle-resource-id",
                                         "message": f"Resource id {resource.get('id')} occurs more than once in this Bundle"})
            if any(issue["severity"] == "error" for issue in result["issues"]):
                result["valid"] = False
                result["dimensions"]["validity"] = max(0, result["dimensions"]["validity"] - 25)
                result["score"] = max(0, result["score"] - 12)
        entry_result = {"index": index, "resourceType": entry["resourceType"],
                        "id": entry["id"], **result}
        entry_results.append(entry_result)
        for issue in result["issues"]:
            all_issues.append({"entry": index, "resourceType": entry["resourceType"],
                               "id": entry["id"], **issue})
        scores.append(result["score"])
        for dimension in dimension_values:
            dimension_values[dimension].append(result["dimensions"][dimension])

    dimensions = {
        key: round(sum(values) / len(values)) if values else 0
        for key, values in dimension_values.items()
    }
    return {"valid": all(item["valid"] for item in entry_results),
            "score": round(sum(scores) / len(scores)) if scores else 0,
            "issues": all_issues, "entries": entry_results, "dimensions": dimensions}
