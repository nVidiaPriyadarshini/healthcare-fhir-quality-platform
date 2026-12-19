# Version 0.3 — local cross-resource reference integrity

## Purpose
Version 0.3 extends the existing validation engine with a bounded resolver for local FHIR-style subject references. It uses the existing SQLAlchemy resource store; no new service, table, route, frontend framework, or deployment component is introduced.

## Current behavior
For a resource with a `subject.reference` in the local `ResourceType/id` form, the API checks whether that exact resource type and logical id have already been ingested.

- A resolved reference is accepted.
- An unresolved local reference is an error and prevents ingestion (HTTP 422).
- A malformed local reference is an error.
- A reference to a resource type outside the platform's supported set is an error.
- Absolute HTTP(S) and URN references are left unresolved because this starter platform has no external FHIR server or canonical resolver.

The lookup is exact and case-sensitive. It checks existence only; it does not verify profile compatibility, patient identity, authorization, version history, or clinical appropriateness.

## API behavior
Both `POST /api/v1/validate` and `POST /api/v1/resources` evaluate local subject references against resources already stored in the database. Validation reports the issue; ingestion rejects resources with error-severity reference issues. To ingest a linked synthetic example, ingest the Patient first and then the Observation.

## Synthetic walkthrough
1. Submit `backend/sample-data/linked-patient.json` to `POST /api/v1/resources`.
2. Submit `backend/sample-data/linked-observation.json`; the subject reference resolves.
3. Submit `backend/sample-data/orphan-observation.json`; the referenced Patient is absent and ingestion returns HTTP 422 with `unresolved-reference`.

All examples are fictional. Do not submit PHI or real patient records.

## Limitations and next steps
This is a local existence check for the `subject` reference only. It is not a general FHIR Reference resolver, does not support contained references, version-specific references, Bundle transaction semantics, external endpoint resolution, or every legal target type for every resource. The supported resource set remains Patient, Observation, and Encounter. Future work can add resource-specific reference policies and transaction/Bundle-aware validation with explicit tests.
