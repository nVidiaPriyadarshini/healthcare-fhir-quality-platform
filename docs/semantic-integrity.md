# Version 0.5 — resource-specific and semantic integrity

## Scope

Version 0.5 adds explicit, deterministic rules to the existing Python quality engine. The rules run through both single-resource validation and collection Bundle validation. No persistence schema, API route, frontend, Docker topology, or CI workflow changes are required.

## Resource-specific subject policy

Within the platform's currently supported resource set:

| Resource | subject target accepted by this starter |
|---|---|
| Observation | Patient |
| Encounter | Patient |

A reference to a supported but disallowed target type returns `disallowed-reference-target`. A target type outside the supported set returns `unsupported-reference-target`. A supported, allowed target whose ID is unavailable returns `unresolved-reference`.

This policy is intentionally narrower than the complete FHIR R4 reference target choices. It must be expanded deliberately alongside support for additional resource types.

## Semantic checks

| Resource / field | Rule | Result |
|---|---|---|
| Patient.birthDate | If present, must be a real ISO calendar date in `YYYY-MM-DD` format and not in the future | Error on failure |
| Observation.effectivePeriod | If present, must be an object; supplied start/end must parse as ISO-8601 and end must not precede start | Error on failure |
| Encounter.period | Same period shape and chronology checks | Error on failure |
| Observation.valueQuantity.value | If supplied, must be numeric; booleans and numeric strings are not accepted | Error on failure |
| Observation.valueQuantity unit | A unit code without a system is flagged for review | Warning |
| Observation.dataAbsentReason | Must not coexist with any `value[x]` element | Error |
| Encounter.status = finished | Missing `period.end` is flagged for review | Warning |

The engine does not set medical reference ranges, interpret patient-specific clinical meaning, transform quantities, or automatically correct source data. Warnings are advisory; errors prevent ingestion under the existing API behavior.

## API behavior

No new endpoint is introduced. The rules are automatically applied to:

- `POST /api/v1/validate`
- `POST /api/v1/resources`
- `POST /api/v1/validate-bundle`
- `POST /api/v1/bundles`

Bundle entries receive the same resource-level checks as standalone resources. The aggregate Bundle result includes the resulting per-entry diagnostics.

## Limitations

These checks are a small, documented semantic-integrity layer—not full FHIR R4 validation, StructureDefinition/profile validation, terminology validation, or clinical decision support. Reference policies cover only the currently supported resource types and subject fields. Date/time parsing is limited to Python's ISO-8601 parser; this is not a complete FHIR date/time precision validator. Use only synthetic data; do not submit PHI or rely on these checks for clinical decisions.
