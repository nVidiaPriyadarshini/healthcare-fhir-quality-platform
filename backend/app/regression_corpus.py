"""Synthetic regression corpus for repeatable FHIR validation comparisons."""

REGRESSION_CORPUS_VERSION = "1.0.0"

# All records are fictional and deliberately include both clean and negative cases.
REGRESSION_CORPUS = [
    {
        "resourceType": "Patient",
        "id": "regression-patient-valid",
        "name": [{"family": "Synthetic"}],
        "gender": "unknown",
        "birthDate": "1985-11-13",
    },
    {
        "resourceType": "Patient",
        "id": "regression-patient-future-date",
        "name": [{"family": "Synthetic"}],
        "gender": "unknown",
        "birthDate": "2099-01-01",
    },
    {
        "resourceType": "Observation",
        "id": "regression-observation-unit-mismatch",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
        "subject": {"reference": "Patient/regression-patient-valid"},
        "valueQuantity": {
            "value": 72,
            "unit": "mg/dL",
            "system": "http://unitsofmeasure.org",
            "code": "mg/dL",
        },
    },
    {
        "resourceType": "Encounter",
        "id": "regression-encounter-invalid-period",
        "status": "finished",
        "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"},
        "subject": {"reference": "Patient/regression-patient-valid"},
        "period": {
            "start": "2026-01-02T10:00:00Z",
            "end": "2026-01-01T10:00:00Z",
        },
    },
]
