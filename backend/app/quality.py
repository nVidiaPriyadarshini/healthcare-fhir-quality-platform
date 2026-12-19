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


def validate_resource(resource: dict[str, Any]) -> dict[str, Any]:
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

    errors = sum(issue["severity"] == "error" for issue in issues)
    warnings = sum(issue["severity"] == "warning" for issue in issues)
    completeness = round(100 * (len(required) - len(missing)) / len(required))
    validity = max(0, 100 - errors * 25)
    consistency = 100
    if any(issue["code"] == "invalid-reference" for issue in issues):
        consistency = 50
    elif any(issue["code"] == "observation-code-unit-mismatch" for issue in issues):
        consistency = 80
    score = max(0, round(completeness * 0.3 + validity * 0.5 + consistency * 0.2)
                - warnings * 2)
    return {"valid": errors == 0, "score": score, "issues": issues,
            "dimensions": {"completeness": completeness, "validity": validity,
                           "consistency": consistency, "uniqueness": 100}}
