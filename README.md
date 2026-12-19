# Healthcare FHIR Data Quality & Validation Platform

A synthetic-data-only starter platform for FHIR R4 validation and healthcare data-quality monitoring.

## Stack
- FastAPI, SQLAlchemy and PostgreSQL 16 (SQLite fallback for local/demo use)
- FHIR R4-oriented validation rules and quality scoring
- React + TypeScript + Vite dashboard
- Docker Compose, Render deployment blueprint and GitHub Actions CI
- Pytest unit and API tests

## Quick start (local)
```bash
docker compose up --build
```
Dashboard: http://localhost:5173 · API: http://localhost:8000 · Swagger: http://localhost:8000/docs

Set POSTGRES_PASSWORD in your environment before using any shared deployment. The default is only for local development.

## Deploy on Render
A Render Blueprint is included in render.yaml. See [Render deployment guide](docs/deployment-render.md) for setup, environment variables, health checks, and free-tier caveats.

The default portfolio blueprint uses a free API service with SQLite fallback and a free static frontend. SQLite storage on a free Render web service is ephemeral and can be lost on restart, sleep, or redeploy. Do not upload PHI or real patient records.

## Tests
```bash
cd backend && pip install -r requirements.txt && pytest -q
cd ../frontend && npm install && npm run build
```

## Version 0.2 — targeted Observation semantic-quality rule
The quality engine includes a small explicit code-to-unit rule registry. For configured LOINC heart-rate code 8867-4, it checks that valueQuantity.system is the UCUM system and valueQuantity.code is /min. A mismatch is an advisory warning, reduces the consistency dimension, and does not automatically reject, convert, or modify the submitted resource.

- Positive synthetic example: backend/sample-data/observation.json
- Negative synthetic example: backend/sample-data/observation-unit-mismatch.json
- Rule details: [Observation semantic rule](docs/observation-semantic-rule.md)

This is a narrow starter rule—not general terminology validation, clinical plausibility checking, or complete FHIR R4/profile conformance.

## Version 0.3 — local cross-resource integrity
The API now resolves local `subject.reference` values in the `ResourceType/id` form against already-ingested resources. Unresolved or malformed local references are errors and prevent ingestion; absolute HTTP(S) and URN references are not externally resolved. Ingest linked resources in dependency order (Patient before Observation). See [cross-resource integrity](docs/cross-resource-integrity.md) and the linked/orphan synthetic fixtures.

## Synthetic examples
FHIR Patient, Observation and Encounter examples are in backend/sample-data/. Submit valid examples to POST /api/v1/resources; validate without persistence using POST /api/v1/validate. The negative unit-mismatch example is intended for validation demonstrations and should return a warning.

See [setup documentation](docs/setup.md), [architecture](docs/architecture.md), and the [FHIR data dictionary](docs/data-dictionary.md). Starter schemas for Patient, Observation and Encounter are in schemas/fhir-r4/.

**Safety and scope:** all included records are fictional. Do not use real patient data. The starter rules are not a complete HL7 FHIR R4/profile conformance validator or a certified clinical system.


## Version 0.4 — Bundle-aware validation and ingestion

The API now supports FHIR `Bundle.type=collection` payloads containing Patient, Observation and Encounter resources. `POST /api/v1/validate-bundle` validates entries together and resolves supported local `ResourceType/id` subject references against both persisted resources and resources elsewhere in the same Bundle, regardless of entry order. `POST /api/v1/bundles` persists the complete collection only after every entry passes validation; a failed Bundle is not partially ingested. Duplicate resource IDs are rejected.

- Synthetic example: [collection-bundle.json](backend/sample-data/collection-bundle.json)
- Detailed behavior, API examples and limitations: [Bundle validation guide](docs/bundle-validation.md)

Only collection Bundles are supported. Transaction and batch request processing, `fullUrl`/URN reference resolution, external reference resolution, general FHIR Reference resolution and full R4/profile validation remain out of scope. The existing single-resource endpoints remain available.


## Version 0.6 — local terminology-aware validation

The Observation quality engine now uses a small, locally maintained registry keyed by coding-system URI and code. The initial reviewed example maps LOINC heart-rate code 8867-4 to UCUM `/min`. Known code/unit mismatches, unknown codes, uncovered coding systems, and incomplete codings produce distinct advisory warnings. Unknown terminology is not automatically treated as invalid because the local registry is intentionally incomplete. The registry can be extended without changing the API or persistence architecture.

See [terminology validation](docs/terminology-validation.md) for registry structure, diagnostics, synthetic tests, and limitations. This is not a terminology server, full FHIR terminology binding validation, or clinical decision support.


## Version 0.7 — versioned validation rule profiles

Validation and ingestion endpoints now accept an optional `profile` query parameter: `default` (backward-compatible full starter checks), `structural`, `semantic`, or `terminology`. Every result reports the selected profile name, version, description, and enabled categories; collection Bundle entries report it too. Unknown profiles return HTTP 400. Existing behavior remains unchanged when the parameter is omitted.

See [validation rule profiles](docs/validation-profiles.md) for the profile catalog, API examples, versioning approach, tests, and limitations.


## Version 0.8 — validation explainability

Validation issues retain their existing fields and now include stable platform rule IDs, categories, diagnostic-catalog versions, plain-language explanations, and advisory remediation guidance. The same metadata is returned for standalone and Bundle validation diagnostics. See [validation explainability and audit metadata](docs/validation-explainability.md). These are local platform identifiers, not official HL7 rules or a regulatory audit trail.

## Version 0.9 — validation profile comparison

The read-only `POST /api/v1/compare-profiles` endpoint evaluates the same resource under two named profiles and reports shared, added, and removed diagnostics, overall and per-dimension score deltas, and validity changes. Defaults compare `structural` with `default`. Comparison results include the full profile metadata and explainability fields from v0.8. This is a rule-selection comparison, not a clinical risk estimate; it does not persist resources or validation history.

See [validation profile comparison](docs/validation-profile-comparison.md) for the API contract, example, tests, and limitations.

## Version 1.0 — interactive validation comparison dashboard

The React dashboard now provides profile selectors, editable synthetic Patient/Observation/Encounter examples, side-by-side diagnostic changes, validity and quality-score summaries, per-dimension deltas, and a downloadable JSON comparison report. It uses the existing read-only `POST /api/v1/compare-profiles` endpoint; no resource is ingested or modified.

See [interactive comparison dashboard](docs/interactive-comparison-dashboard.md) for usage, configuration, and limitations.



## Version 1.1 — validation rule governance

The platform exposes a read-only, versioned rule catalogue at `GET /api/v1/rules`. Trusted operators can use the `FHIR_RULE_OVERRIDES` deployment environment variable to disable selected diagnostic rules or override their severity (`warning` / `error`). Disabled diagnostics are removed before validity and score calculation; severity changes are also reflected in validity and scoring. All rules remain enabled with their existing severity when no override is supplied.

See [validation rule governance](docs/validation-rule-governance.md) for configuration examples, validation behaviour, versioning expectations, and limitations. This is deployment-level configuration, not an authenticated in-app rule editor or an immutable audit/approval system.


## Version 1.2 — validation regression and change impact

A versioned synthetic regression corpus can be evaluated across two local validation profiles. The API reports newly introduced/resolved diagnostics, validity flips, and score deltas. The dashboard now includes a read-only view of the effective v1.1 rule configuration and an interactive regression-suite panel.

- `GET /api/v1/regression/corpus` — corpus version and resource inventory
- `POST /api/v1/regression?baseline_profile=structural&comparison_profile=default` — run the built-in corpus
- [Regression and impact guide](docs/validation-regression-impact.md)

This compares current profile behaviour, not historical Git commits; findings require review and score changes are not clinical risk estimates. Use synthetic data only.
