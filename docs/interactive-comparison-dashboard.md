# Version 1.0 — interactive validation comparison dashboard

The existing React dashboard now includes an interactive client for the v0.9 profile-comparison API.

## Using the dashboard

1. Start the API and frontend using the local setup instructions.
2. Open the dashboard at http://localhost:5173.
3. Select a baseline and comparison profile. Supported values are `structural`, `semantic`, `terminology`, and `default`.
4. Choose a synthetic Patient, Observation, or Encounter example. The JSON is editable for controlled experiments.
5. Select **Compare validation profiles**.
6. Review the baseline and comparison scores, validity, score delta, dimension deltas, and added/removed/unchanged diagnostics.
7. Use **Export JSON report** to save the complete comparison response with a generation timestamp.

The dashboard calls `POST /api/v1/compare-profiles`. It does not ingest or modify the resource. The report is a client-side JSON export of the returned comparison; it is not an immutable audit record.

## Configuration

The dashboard uses `VITE_API_URL` when configured, otherwise it calls `http://localhost:8000`. Configure the API's `CORS_ORIGINS` to include the deployed frontend origin. The default local origins remain supported.

## Limitations and safe use

- The examples are synthetic and may intentionally trigger diagnostics to demonstrate profile differences.
- The dashboard compares local starter profiles, not official implementation guides or clinical protocols.
- A score delta reflects the platform's configured rule selection; it is not a clinical risk estimate or a measure of patient health.
- JSON export is a convenience artifact, not tamper-evident storage, a signed record, or a regulatory audit trail.
- No new dependencies, backend routes, database schema, or persistence behavior are introduced in this dashboard increment.
- Do not submit PHI or real patient records. This platform is not a certified clinical system or a complete FHIR R4 conformance validator.
