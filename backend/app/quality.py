from datetime import date, datetime
import json
import os
from typing import Any

SUPPORTED_TYPES = {"Patient", "Observation", "Encounter"}
SUBJECT_TARGET_TYPES = {"Observation": {"Patient"}, "Encounter": {"Patient"}}
UCUM_SYSTEM = "http://unitsofmeasure.org"
LOINC_SYSTEM = "http://loinc.org"

# Local, reviewed starter registry. Add entries only after terminology/domain review.
# Keys are (system URI, code); values describe the code and its expected UCUM unit.
OBSERVATION_TERMINOLOGY_REGISTRY: dict[tuple[str, str], dict[str, str]] = {
    (LOINC_SYSTEM, "8867-4"): {"display": "Heart rate", "ucum_unit": "/min"},
}
KNOWN_OBSERVATION_CODE_SYSTEMS = {LOINC_SYSTEM}


# Versioned local rule profiles. Core shape/status checks always remain enabled.
# Profile versions are explicit so clients can record exactly which rule set ran.
VALIDATION_RULE_PROFILES: dict[str, dict[str, Any]] = {
    "default": {
        "version": "1.0.0",
        "description": "Complete starter checks: core, references, semantics, and terminology.",
        "categories": {"core", "references", "semantics", "terminology"},
    },
    "structural": {
        "version": "1.0.0",
        "description": "Core supported-resource checks and local subject-reference integrity.",
        "categories": {"core", "references"},
    },
    "semantic": {
        "version": "1.0.0",
        "description": "Core checks, local references, and bounded resource-specific semantic checks.",
        "categories": {"core", "references", "semantics"},
    },
    "terminology": {
        "version": "1.0.0",
        "description": "All starter checks, including local terminology and code-to-unit diagnostics.",
        "categories": {"core", "references", "semantics", "terminology"},
    },
}


# Platform-owned explainability metadata; these are not official HL7 rule identifiers.
DIAGNOSTIC_CATALOG_VERSION = "1.0.0"
DIAGNOSTIC_CATALOG: dict[str, dict[str, str]] = {
    "unsupported-resource": {"rule_id": "FHIRQ-001", "category": "core", "explanation": "Unsupported resourceType for this platform.", "remediation": "Submit Patient, Observation, or Encounter, or extend the supported resource policy."},
    "missing-required-data": {"rule_id": "FHIRQ-002", "category": "core", "explanation": "A recommended field used by the completeness score is absent.", "remediation": "Populate the field when available; this is advisory in the current implementation."},
    "invalid-gender": {"rule_id": "FHIRQ-003", "category": "core", "explanation": "Patient.gender is outside the locally supported code set.", "remediation": "Use male, female, other, or unknown when appropriate."},
    "invalid-observation-status": {"rule_id": "FHIRQ-004", "category": "core", "explanation": "Observation.status is outside the locally supported code set.", "remediation": "Check the source status against the supported FHIR R4 status codes."},
    "invalid-encounter-status": {"rule_id": "FHIRQ-005", "category": "core", "explanation": "Encounter.status is outside the locally supported code set.", "remediation": "Check the source status against the supported FHIR R4 status codes."},
    "invalid-reference": {"rule_id": "FHIRQ-006", "category": "references", "explanation": "subject is not shaped as an object containing a reference string.", "remediation": "Provide a subject Reference-like object with a reference string."},
    "invalid-local-reference": {"rule_id": "FHIRQ-007", "category": "references", "explanation": "A local subject reference is not in ResourceType/id form.", "remediation": "Correct the local reference or use an external reference only with an appropriate resolver."},
    "unsupported-reference-target": {"rule_id": "FHIRQ-008", "category": "references", "explanation": "The local reference targets a resource type unsupported by this platform.", "remediation": "Use a supported target or extend the resolver policy."},
    "disallowed-reference-target": {"rule_id": "FHIRQ-009", "category": "references", "explanation": "The subject reference target is disallowed by the local subject policy.", "remediation": "Observation.subject and Encounter.subject should reference Patient under the current policy."},
    "unresolved-reference": {"rule_id": "FHIRQ-010", "category": "references", "explanation": "The local subject reference does not match an available resource.", "remediation": "Check the target type and id, then include or ingest the referenced resource."},
    "invalid-period": {"rule_id": "FHIRQ-011", "category": "semantics", "explanation": "A period value is not represented as an object.", "remediation": "Represent the period as an object with optional start and end values."},
    "invalid-period-start": {"rule_id": "FHIRQ-012", "category": "semantics", "explanation": "The period start is not a supported ISO-8601 date/time.", "remediation": "Correct the start value."},
    "invalid-period-end": {"rule_id": "FHIRQ-013", "category": "semantics", "explanation": "The period end is not a supported ISO-8601 date/time.", "remediation": "Correct the end value."},
    "period-end-before-start": {"rule_id": "FHIRQ-014", "category": "semantics", "explanation": "The period end is earlier than its start.", "remediation": "Review source timestamps and correct chronology; the platform does not alter dates."},
    "incomparable-period-timezones": {"rule_id": "FHIRQ-015", "category": "semantics", "explanation": "The period endpoints use incomparable timezone representations.", "remediation": "Provide comparable timezone-aware values or consistent date-only values."},
    "invalid-patient-birthdate": {"rule_id": "FHIRQ-016", "category": "semantics", "explanation": "Patient.birthDate is not a valid YYYY-MM-DD calendar date.", "remediation": "Provide a valid date in YYYY-MM-DD format, or omit it if unavailable."},
    "future-patient-birthdate": {"rule_id": "FHIRQ-017", "category": "semantics", "explanation": "Patient.birthDate is later than the current date.", "remediation": "Verify and correct the source date if erroneous."},
    "observation-value-absent-reason-conflict": {"rule_id": "FHIRQ-018", "category": "semantics", "explanation": "Observation contains both dataAbsentReason and value[x].", "remediation": "Retain the value or dataAbsentReason as appropriate, not both."},
    "invalid-observation-quantity": {"rule_id": "FHIRQ-019", "category": "semantics", "explanation": "Observation.valueQuantity is not an object.", "remediation": "Represent valueQuantity as a Quantity object."},
    "non-numeric-observation-quantity": {"rule_id": "FHIRQ-020", "category": "semantics", "explanation": "Observation.valueQuantity.value is not a JSON number.", "remediation": "Provide a numeric JSON value rather than text."},
    "quantity-code-without-system": {"rule_id": "FHIRQ-021", "category": "semantics", "explanation": "A Quantity unit code is present without a coding system.", "remediation": "Provide the relevant unit system URI with the code."},
    "incomplete-observation-coding": {"rule_id": "FHIRQ-022", "category": "terminology", "explanation": "An Observation coding is missing system or code.", "remediation": "Provide both when known; incomplete codings cannot be checked locally."},
    "unknown-observation-code": {"rule_id": "FHIRQ-023", "category": "terminology", "explanation": "The code is not in this platform's limited registry; this is not a validity conclusion.", "remediation": "Verify against the authoritative terminology source; extend the local registry only after review."},
    "unknown-observation-code-system": {"rule_id": "FHIRQ-024", "category": "terminology", "explanation": "The coding system is not covered by the local registry.", "remediation": "Verify the system URI and consult its authoritative terminology service."},
    "observation-code-unit-mismatch": {"rule_id": "FHIRQ-025", "category": "terminology", "explanation": "The registered Observation code expects a different UCUM unit.", "remediation": "Review the source code and unit together; the platform does not convert values."},
    "invalid-bundle": {"rule_id": "FHIRQ-026", "category": "bundle", "explanation": "The payload is not a FHIR Bundle object.", "remediation": "Submit a JSON object with resourceType set to Bundle."},
    "unsupported-bundle-type": {"rule_id": "FHIRQ-027", "category": "bundle", "explanation": "Only collection Bundles are supported.", "remediation": "Use Bundle.type=collection; transaction and batch semantics are not implemented."},
    "empty-bundle": {"rule_id": "FHIRQ-028", "category": "bundle", "explanation": "The Bundle has no non-empty entry array.", "remediation": "Provide at least one Bundle.entry containing a resource."},
    "invalid-bundle-entry": {"rule_id": "FHIRQ-029", "category": "bundle", "explanation": "A Bundle.entry does not contain a resource object.", "remediation": "Add a resource object or remove the malformed entry."},
    "missing-resource-id": {"rule_id": "FHIRQ-030", "category": "bundle", "explanation": "A bundled resource has no non-empty id.", "remediation": "Provide a unique, non-empty resource id."},
    "finished-encounter-without-end": {"rule_id": "FHIRQ-032", "category": "semantics", "explanation": "Encounter.status is finished but Encounter.period.end is absent.", "remediation": "Confirm whether the end time is known and populate it when supported by the source record."},
    "duplicate-bundle-resource-id": {"rule_id": "FHIRQ-031", "category": "bundle", "explanation": "A resource id occurs more than once in the Bundle.", "remediation": "Assign distinct resource ids and update references as needed."},
}

# Operator-controlled overrides are supplied as trusted deployment configuration.
# Example: {"future-patient-birthdate":{"enabled":false},
#           "observation-code-unit-mismatch":{"severity":"error"}}
RULE_CONFIGURATION_VERSION = "1.0.0"
# Rules that protect core resource and Bundle processing invariants.
PROTECTED_RULE_CODES = {
    "unsupported-resource", "invalid-reference", "invalid-local-reference",
    "unsupported-reference-target", "disallowed-reference-target",
    "unresolved-reference", "invalid-bundle", "unsupported-bundle-type",
    "empty-bundle", "invalid-bundle-entry", "missing-resource-id",
    "duplicate-bundle-resource-id",
}


def get_rule_configuration(overrides_json: str | None = None) -> dict[str, Any]:
    """Return a validated, versioned view of local rules and operator overrides."""
    raw = os.getenv("FHIR_RULE_OVERRIDES", "{}") if overrides_json is None else overrides_json
    try:
        overrides = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("FHIR_RULE_OVERRIDES must be a valid JSON object") from exc
    if not isinstance(overrides, dict):
        raise ValueError("FHIR_RULE_OVERRIDES must be a JSON object")

    unknown = sorted(set(overrides) - set(DIAGNOSTIC_CATALOG))
    if unknown:
        raise ValueError(f"Unknown rule code(s) in FHIR_RULE_OVERRIDES: {', '.join(unknown)}")

    normalized: dict[str, dict[str, Any]] = {}
    for code, override in overrides.items():
        if not isinstance(override, dict) or set(override) - {"enabled", "severity"}:
            raise ValueError(f"Invalid override for rule: {code}")
        if "enabled" in override and not isinstance(override["enabled"], bool):
            raise ValueError(f"Rule {code}.enabled must be boolean")
        if "severity" in override and override["severity"] not in {"error", "warning"}:
            raise ValueError(f"Rule {code}.severity must be 'error' or 'warning'")
        if code in PROTECTED_RULE_CODES and override.get("enabled") is False:
            raise ValueError(f"Rule {code} is protected and cannot be disabled")
        if code in PROTECTED_RULE_CODES and override.get("severity") == "warning":
            raise ValueError(f"Rule {code} is protected and cannot be demoted to warning")
        normalized[code] = dict(override)

    rules = []
    for code, metadata in sorted(DIAGNOSTIC_CATALOG.items()):
        override = normalized.get(code, {})
        rules.append({
            "code": code,
            "rule_id": metadata["rule_id"],
            "category": metadata["category"],
            "rule_version": DIAGNOSTIC_CATALOG_VERSION,
            "enabled": override.get("enabled", True),
            "can_disable": code not in PROTECTED_RULE_CODES,
            "severity_override": override.get("severity"),
        })
    return {
        "configuration_version": RULE_CONFIGURATION_VERSION,
        "catalog_version": DIAGNOSTIC_CATALOG_VERSION,
        "override_count": len(normalized),
        "rules": rules,
    }


def _apply_rule_configuration(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter disabled diagnostics and apply explicitly configured severity overrides."""
    configuration = get_rule_configuration()
    rules = {rule["code"]: rule for rule in configuration["rules"]}
    configured = []
    for issue in issues:
        rule = rules.get(issue.get("code"))
        if rule is None or not rule["enabled"]:
            continue
        updated = dict(issue)
        if rule["severity_override"] is not None:
            updated["severity"] = rule["severity_override"]
        configured.append(updated)
    return configured



def _enrich_issues(issues: list[dict[str, Any]], profile_info: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach rule metadata while preserving all legacy diagnostic fields."""
    enriched = []
    for issue in issues:
        metadata = DIAGNOSTIC_CATALOG.get(issue.get("code"))
        if metadata is None:
            raise ValueError(f"Diagnostic code is missing catalog metadata: {issue.get('code')}")
        enriched.append({**issue, **metadata, "severity": issue["severity"], "rule_version": DIAGNOSTIC_CATALOG_VERSION, "profile_name": profile_info["name"], "profile_version": profile_info["version"]})
    return enriched


def get_validation_profile(name: str) -> dict[str, Any]:
    """Return a defensive profile description or raise ValueError for unknown names."""
    profile = VALIDATION_RULE_PROFILES.get(name)
    if profile is None:
        raise ValueError(f"Unknown validation profile: {name}")
    return {
        "name": name,
        "version": profile["version"],
        "description": profile["description"],
        "categories": sorted(profile["categories"]),
    }


def _observation_terminology_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    code_concept = resource.get("code")
    if not isinstance(code_concept, dict):
        return []
    codings = code_concept.get("coding")
    if not isinstance(codings, list):
        return []

    issues: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for coding in codings:
        if not isinstance(coding, dict):
            continue
        system, code = coding.get("system"), coding.get("code")
        if not isinstance(system, str) or not system or not isinstance(code, str) or not code:
            issues.append({
                "severity": "warning",
                "code": "incomplete-observation-coding",
                "message": "Observation.code.coding should include both system and code for local terminology checks",
            })
            continue
        key = (system, code)
        if key in seen:
            continue
        seen.add(key)
        if key in OBSERVATION_TERMINOLOGY_REGISTRY:
            continue
        if system in KNOWN_OBSERVATION_CODE_SYSTEMS:
            issues.append({
                "severity": "warning",
                "code": "unknown-observation-code",
                "message": f"Code {code} is not present in this platform's local registry for {system}; no validity conclusion is made",
            })
        else:
            issues.append({
                "severity": "warning",
                "code": "unknown-observation-code-system",
                "message": f"Coding system {system} is not covered by this platform's local registry; no validity conclusion is made",
            })
    return issues


def _observation_unit_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    code_concept = resource.get("code")
    quantity = resource.get("valueQuantity")
    if not isinstance(code_concept, dict) or not isinstance(quantity, dict):
        return []

    expected_units = {
        OBSERVATION_TERMINOLOGY_REGISTRY[(coding.get("system"), coding.get("code"))]["ucum_unit"]
        for coding in code_concept.get("coding", [])
        if isinstance(coding, dict)
        and (coding.get("system"), coding.get("code")) in OBSERVATION_TERMINOLOGY_REGISTRY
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
    allowed_targets = SUBJECT_TARGET_TYPES.get(resource.get("resourceType"), set())
    if target_type not in allowed_targets:
        return [{"severity": "error", "code": "disallowed-reference-target",
                 "message": f"{resource.get('resourceType')}.subject does not allow a {target_type} target in this platform's supported reference policy"}]
    if (target_type, target_id) not in available_references:
        return [{"severity": "error", "code": "unresolved-reference",
                 "message": f"Subject reference {reference} does not match an available resource"}]
    return []



def _parse_fhir_datetime(value: Any) -> datetime | None:
    """Parse the ISO-8601 date/time subset used by these synthetic fixtures."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _period_issues(period: Any, label: str) -> list[dict[str, str]]:
    if period is None:
        return []
    if not isinstance(period, dict):
        return [{"severity": "error", "code": "invalid-period",
                 "message": f"{label} must be an object"}]
    issues = []
    start, end = period.get("start"), period.get("end")
    parsed_start = _parse_fhir_datetime(start) if start is not None else None
    parsed_end = _parse_fhir_datetime(end) if end is not None else None
    if start is not None and parsed_start is None:
        issues.append({"severity": "error", "code": "invalid-period-start",
                       "message": f"{label}.start must be a valid ISO-8601 date/time"})
    if end is not None and parsed_end is None:
        issues.append({"severity": "error", "code": "invalid-period-end",
                       "message": f"{label}.end must be a valid ISO-8601 date/time"})
    if parsed_start is not None and parsed_end is not None:
        try:
            if parsed_end < parsed_start:
                issues.append({"severity": "error", "code": "period-end-before-start",
                               "message": f"{label}.end must not be earlier than {label}.start"})
        except TypeError:
            issues.append({"severity": "error", "code": "incomparable-period-timezones",
                           "message": f"{label}.start and {label}.end must use comparable timezone representations"})
    return issues


def _patient_semantic_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    birth_date = resource.get("birthDate")
    if birth_date is None:
        return []
    if not isinstance(birth_date, str):
        return [{"severity": "error", "code": "invalid-patient-birthdate",
                 "message": "Patient.birthDate must use YYYY-MM-DD format"}]
    if len(birth_date) != 10 or birth_date[4:5] != "-" or birth_date[7:8] != "-":
        return [{"severity": "error", "code": "invalid-patient-birthdate",
                 "message": "Patient.birthDate must use YYYY-MM-DD format"}]
    try:
        parsed = date.fromisoformat(birth_date)
    except ValueError:
        return [{"severity": "error", "code": "invalid-patient-birthdate",
                 "message": "Patient.birthDate must use a valid YYYY-MM-DD date"}]
    if parsed > date.today():
        return [{"severity": "error", "code": "future-patient-birthdate",
                 "message": "Patient.birthDate must not be in the future"}]
    return []


def _observation_semantic_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    issues = _period_issues(resource.get("effectivePeriod"), "Observation.effectivePeriod")
    has_value = any(key.startswith("value") for key in resource)
    if resource.get("dataAbsentReason") is not None and has_value:
        issues.append({"severity": "error", "code": "observation-value-absent-reason-conflict",
                       "message": "Observation must not contain both dataAbsentReason and value[x]"})
    quantity = resource.get("valueQuantity")
    if quantity is not None:
        if not isinstance(quantity, dict):
            issues.append({"severity": "error", "code": "invalid-observation-quantity",
                           "message": "Observation.valueQuantity must be an object"})
        else:
            value = quantity.get("value")
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
                issues.append({"severity": "error", "code": "non-numeric-observation-quantity",
                               "message": "Observation.valueQuantity.value must be numeric"})
            if quantity.get("code") and not quantity.get("system"):
                issues.append({"severity": "warning", "code": "quantity-code-without-system",
                               "message": "A Quantity code is supplied without a coding system; verify the unit semantics"})
    return issues


def _encounter_semantic_issues(resource: dict[str, Any]) -> list[dict[str, str]]:
    issues = _period_issues(resource.get("period"), "Encounter.period")
    period = resource.get("period")
    if resource.get("status") == "finished" and (
        not isinstance(period, dict) or not period.get("end")
    ):
        issues.append({"severity": "warning", "code": "finished-encounter-without-end",
                       "message": "Encounter.status is finished but Encounter.period.end is absent"})
    return issues


def validate_resource(
    resource: dict[str, Any],
    available_references: set[tuple[str, str]] | None = None,
    profile: str = "default",
) -> dict[str, Any]:
    profile_info = get_validation_profile(profile)
    enabled = set(VALIDATION_RULE_PROFILES[profile]["categories"])
    issues = []
    kind = resource.get("resourceType")
    if kind not in SUPPORTED_TYPES:
        issues.append({"severity": "error", "code": "unsupported-resource",
                       "message": "resourceType must be Patient, Observation, or Encounter"})
        issues = _apply_rule_configuration(issues)
        return {"valid": False, "score": 0, "issues": _enrich_issues(issues, profile_info),
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100},
                "profile": profile_info}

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
        if "terminology" in enabled:
            issues.extend(_observation_terminology_issues(resource))
            issues.extend(_observation_unit_issues(resource))
        if "semantics" in enabled:
            issues.extend(_observation_semantic_issues(resource))
    if kind == "Patient" and "semantics" in enabled:
        issues.extend(_patient_semantic_issues(resource))
    if kind == "Encounter" and resource.get("status") not in {
        "planned", "in-progress", "onleave", "finished", "cancelled", "entered-in-error"
    }:
        issues.append({"severity": "error", "code": "invalid-encounter-status",
                       "message": "Invalid Encounter.status code"})
    if kind == "Encounter" and "semantics" in enabled:
        issues.extend(_encounter_semantic_issues(resource))

    ref = resource.get("subject")
    if ref is not None and (
        not isinstance(ref, dict) or not isinstance(ref.get("reference"), str)
    ):
        issues.append({"severity": "error", "code": "invalid-reference",
                       "message": "subject must contain a reference string"})

    if "references" in enabled and available_references is not None:
        issues.extend(_reference_issues(resource, available_references))

    issues = _apply_rule_configuration(issues)
    errors = sum(issue["severity"] == "error" for issue in issues)
    warnings = sum(issue["severity"] == "warning" for issue in issues)
    completeness = round(100 * (len(required) - len(missing)) / len(required))
    validity = max(0, 100 - errors * 25)
    consistency = 100
    consistency_codes = {
        "invalid-reference", "invalid-local-reference", "unsupported-reference-target",
        "disallowed-reference-target", "unresolved-reference", "period-end-before-start",
        "invalid-period", "invalid-period-start", "invalid-period-end",
        "incomparable-period-timezones", "invalid-patient-birthdate",
        "future-patient-birthdate", "non-numeric-observation-quantity",
        "invalid-observation-quantity", "observation-value-absent-reason-conflict",
    }
    if any(issue["code"] in consistency_codes for issue in issues):
        consistency = 50
    elif any(issue["code"] == "observation-code-unit-mismatch" for issue in issues):
        consistency = 80
    score = max(0, round(completeness * 0.3 + validity * 0.5 + consistency * 0.2)
                - warnings * 2)
    return {"valid": errors == 0, "score": score, "issues": _enrich_issues(issues, profile_info),
            "dimensions": {"completeness": completeness, "validity": validity,
                           "consistency": consistency, "uniqueness": 100},
            "profile": profile_info}


def validate_bundle(
    bundle: dict[str, Any],
    available_references: set[tuple[str, str]] | None = None,
    profile: str = "default",
) -> dict[str, Any]:
    """Validate a bounded FHIR collection Bundle against persisted and bundled resources."""
    profile_info = get_validation_profile(profile)
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        issue = {"severity": "error", "code": "invalid-bundle",
                 "message": "Payload resourceType must be Bundle"}
        configured_issues = _apply_rule_configuration([issue])
        return {"valid": False, "score": 0, "issues": _enrich_issues(configured_issues, profile_info), "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100},
                "profile": profile_info}
    if bundle.get("type") != "collection":
        issue = {"severity": "error", "code": "unsupported-bundle-type",
                 "message": "Only Bundle.type=collection is supported; transaction and batch semantics are not implemented"}
        configured_issues = _apply_rule_configuration([issue])
        return {"valid": False, "score": 0, "issues": _enrich_issues(configured_issues, profile_info), "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100},
                "profile": profile_info}
    raw_entries = bundle.get("entry")
    if not isinstance(raw_entries, list) or not raw_entries:
        issue = {"severity": "error", "code": "empty-bundle",
                 "message": "Bundle.entry must be a non-empty array"}
        configured_issues = _apply_rule_configuration([issue])
        return {"valid": False, "score": 0, "issues": _enrich_issues(configured_issues, profile_info), "entries": [],
                "dimensions": {"completeness": 0, "validity": 0,
                               "consistency": 0, "uniqueness": 100},
                "profile": profile_info}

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
                                     "consistency": 0, "uniqueness": 100},
                      "profile": profile_info}
        else:
            result = validate_resource(resource, bundle_references, profile)
            if not isinstance(resource.get("id"), str) or not resource.get("id"):
                result["issues"].append({"severity": "error", "code": "missing-resource-id",
                                         "message": "Each bundled resource must have a non-empty id"})
            if index in duplicate_indexes:
                result["issues"].append({"severity": "error", "code": "duplicate-bundle-resource-id",
                                         "message": f"Resource id {resource.get('id')} occurs more than once in this Bundle"})
        result["issues"] = _apply_rule_configuration(result["issues"])
        if any(issue["severity"] == "error" for issue in result["issues"]):
                result["valid"] = False
                result["dimensions"]["validity"] = max(0, result["dimensions"]["validity"] - 25)
                result["score"] = max(0, result["score"] - 12)
        result["issues"] = _enrich_issues(result["issues"], profile_info)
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
            "issues": all_issues, "entries": entry_results, "dimensions": dimensions,
            "profile": profile_info}

def compare_validation_profiles(
    resource: dict[str, Any],
    baseline_profile: str,
    comparison_profile: str,
    available_references: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Run identical input through two profiles and classify diagnostic differences."""
    if baseline_profile == comparison_profile:
        raise ValueError("baseline_profile and comparison_profile must be different")

    baseline = validate_resource(resource, available_references, baseline_profile)
    comparison = validate_resource(resource, available_references, comparison_profile)

    def issue_key(issue: dict[str, Any]) -> tuple[str, str]:
        # Include message so multiple instances of one rule (for example missing fields)
        # remain distinguishable without relying on array position.
        return issue.get("code", ""), issue.get("message", "")

    baseline_by_key = {issue_key(issue): issue for issue in baseline["issues"]}
    comparison_by_key = {issue_key(issue): issue for issue in comparison["issues"]}
    shared_keys = baseline_by_key.keys() & comparison_by_key.keys()
    added_keys = comparison_by_key.keys() - baseline_by_key.keys()
    removed_keys = baseline_by_key.keys() - comparison_by_key.keys()

    dimension_deltas = {
        key: comparison["dimensions"][key] - baseline["dimensions"][key]
        for key in baseline["dimensions"]
    }
    return {
        "resource": {
            "resourceType": resource.get("resourceType"),
            "id": resource.get("id"),
        },
        "baseline": baseline,
        "comparison": comparison,
        "diagnostic_changes": {
            "unchanged": [baseline_by_key[key] for key in sorted(shared_keys)],
            "added": [comparison_by_key[key] for key in sorted(added_keys)],
            "removed": [baseline_by_key[key] for key in sorted(removed_keys)],
        },
        "score_comparison": {
            "baseline": baseline["score"],
            "comparison": comparison["score"],
            "delta": comparison["score"] - baseline["score"],
            "dimension_deltas": dimension_deltas,
        },
        "validity_changed": baseline["valid"] != comparison["valid"],
        "validity": {
            "baseline": baseline["valid"],
            "comparison": comparison["valid"],
        },
        "interpretation": (
            "The same resource was evaluated under two local rule profiles. "
            "A score or diagnostic difference reflects rule selection, not a "
            "clinical risk estimate or a change to the submitted resource."
        ),
    }

