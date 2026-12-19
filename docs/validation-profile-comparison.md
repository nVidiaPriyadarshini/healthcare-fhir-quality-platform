# Version 0.9 — validation profile comparison

## Purpose

Version 0.9 runs the same submitted resource through two named local validation profiles and reports the differences. It does not modify or persist the resource and does not replace the existing validation or ingestion endpoints.

## API

`POST /api/v1/compare-profiles?baseline_profile=structural&comparison_profile=default`

Submit one FHIR resource as the JSON body. Both profile parameters are optional; defaults are `structural` and `default`. They must identify two different supported profiles. Unknown or identical profiles return HTTP 400.

The response contains:
- `baseline` and `comparison`: complete validation results, including scores, dimensions, profile metadata, and explainable diagnostics.
- `diagnostic_changes.unchanged`: diagnostics present in both results.
- `diagnostic_changes.added`: diagnostics present only under the comparison profile.
- `diagnostic_changes.removed`: diagnostics present only under the baseline profile.
- `score_comparison`: both overall scores, comparison-minus-baseline delta, and per-dimension deltas.
- `validity` and `validity_changed`: whether the valid/invalid result differs.
- `interpretation`: a reminder that differences reflect local rule selection, not clinical risk.

Diagnostic matching uses the diagnostic code and message so multiple missing-field diagnostics remain distinct. The resource is evaluated twice against the same currently available local references. The endpoint is read-only and does not create validation-history rows.

## Example

```bash
curl -X POST 'http://localhost:8000/api/v1/compare-profiles?baseline_profile=structural&comparison_profile=default' \
  -H 'Content-Type: application/json' \
  -d '{
    "resourceType": "Patient",
    "id": "synthetic-comparison-patient",
    "name": [{"family": "Synthetic"}],
    "gender": "unknown",
    "birthDate": "2099-01-01"
  }'
```

In this synthetic example, the structural profile does not run the bounded birth-date semantic check, while the default profile reports a future birth-date diagnostic. The score delta is a change in this platform's rule-based quality score, not a clinical assessment.

## Scope and limitations

- Only one resource is compared per request; Bundle comparison is not included.
- Profiles and their versions remain locally maintained, not official implementation guides.
- The comparison is deterministic only relative to the submitted resource, the current date-dependent rules, the selected profile versions, and the local reference set at request time.
- The endpoint does not persist comparison snapshots, profile definitions, or an immutable audit record.
- A score increase or decrease must not be interpreted as improved or worsened patient health, clinical risk, or fitness for care.
- Use synthetic data only. This feature is not a complete FHIR R4 conformance validator or a certified clinical system.

## Tests

`backend/tests/test_validation_comparison.py` covers profile-specific diagnostics, shared diagnostics, score and dimension deltas, validity changes, and identical-profile rejection. API tests cover successful comparisons and HTTP 400 responses for invalid profile selections.
