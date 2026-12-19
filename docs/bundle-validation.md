# Version 0.4 — Bundle-aware validation

## Purpose

FHIR resources are often exchanged as related groups. Version 0.4 adds bounded support for validating and ingesting a collection Bundle so a resource can refer to another resource in the same submitted collection without requiring the target to be ingested first.

## Supported Bundle shape

The starter supports a FHIR JSON Bundle with:

- `resourceType: "Bundle"`
- `type: "collection"`
- A non-empty `entry` array
- A `resource` object in each entry
- A supported resource type (`Patient`, `Observation`, or `Encounter`) and non-empty resource `id`

Example: [collection-bundle.json](../backend/sample-data/collection-bundle.json).

## Endpoints

### Validate without ingesting

`POST /api/v1/validate-bundle`

The endpoint validates every entry and returns an aggregate result plus per-entry results. Local `subject.reference` values in `ResourceType/id` form are checked against the union of already-ingested resources and supported resources in the submitted Bundle. Entry order does not matter. A validation-history record is written for each entry, as with standalone validation.

### Validate and ingest atomically

`POST /api/v1/bundles`

The endpoint validates the entire collection before writing anything. If every entry is valid and all resource IDs are unique both within the Bundle and against the database, the entries are persisted together and the API returns HTTP 201. If validation fails, the API returns HTTP 422. If an ID already exists in storage, it returns HTTP 409. A failed validation does not partially persist Bundle entries.

Example request:

```bash
curl -X POST http://localhost:8000/api/v1/bundles \
  -H "Content-Type: application/json" \
  --data-binary @backend/sample-data/collection-bundle.json
```

For validation without persistence, use the same request body with `/api/v1/validate-bundle`.

## Validation behavior

- Each entry is passed through the existing resource-level quality rules.
- The available local-reference index includes both persisted resources and resources in the current Bundle.
- A local reference can point forward or backward in Bundle entry order.
- Duplicate IDs within the Bundle are reported as errors; IDs already stored are rejected by ingestion.
- Aggregate score and dimensions are arithmetic averages of the entry results. They are demo summaries, not clinical or industry-standard quality measures.
- Existing single-resource endpoints and the existing database schema remain in place.

## Deliberate limitations

This increment is not a general FHIR Bundle processor or complete FHIR R4 validator. It does not implement:

- `transaction` or `batch` Bundle processing or HTTP interaction semantics
- `fullUrl` mapping or URN-to-entry reference resolution
- Contained, version-specific, external HTTP(S), or canonical reference resolution
- All FHIR reference-bearing elements or resource-specific target-type policies
- FHIR StructureDefinition/profile, terminology, invariant, or clinical validation

Use only fictional synthetic data. Do not submit PHI or use the platform for clinical decisions.
