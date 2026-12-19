# Version 0.7 — versioned validation rule profiles

## Purpose

Version 0.7 introduces named, versioned rule profiles so a caller can choose a documented subset of the platform's starter checks. The selected profile and version are returned with every successful or invalid validation result, including collection Bundle results and per-entry results.

## Built-in profiles

| Profile | Version | Enabled categories | Intended use |
|---|---|---|---|
| `default` | `1.0.0` | Core, references, semantics, terminology | Backward-compatible full starter rule set |
| `structural` | `1.0.0` | Core, references | Basic supported-resource checks and local subject-reference checks |
| `semantic` | `1.0.0` | Core, references, semantics | Add bounded resource-specific semantic checks |
| `terminology` | `1.0.0` | Core, references, semantics, terminology | Full starter checks including the local terminology registry |

Core checks remain enabled in every profile. The current `terminology` profile is intentionally equivalent to `default`; it is an explicit named alias that makes terminology-aware intent visible to callers.

Profile definitions live in `VALIDATION_RULE_PROFILES` in `backend/app/quality.py`. Each profile has a semantic version, description, and enabled category set. Add or change a profile only with tests and a version update when its behavior changes.

## API selection

All existing validation and ingestion endpoints accept an optional `profile` query parameter. Omitting it selects `default`, preserving existing behavior.

- `POST /api/v1/validate?profile=structural`
- `POST /api/v1/validate-bundle?profile=semantic`
- `POST /api/v1/resources?profile=default`
- `POST /api/v1/bundles?profile=terminology`

Unknown profile names return HTTP 400. The response includes a `profile` object containing `name`, `version`, `description`, and sorted `categories`. Bundle entry results carry the same profile metadata. Clients that archive validation outputs should retain this metadata with the result to support later interpretation and reproducibility.

The default profile preserves the prior rule selection. No database schema, persistence model, frontend, Docker topology, or CI workflow change is required. Existing validation history continues to store issues and scores; this increment does not add a profile column to the database.

## Tests

`backend/tests/test_validation_profiles.py` covers the default profile, structural and semantic selection, unknown profile rejection, defensive profile metadata, and Bundle propagation. API tests cover query-parameter selection and HTTP 400 behavior.

## Limitations and governance

These are local starter rule profiles, not official FHIR implementation guides, jurisdictional policies, or clinical protocols. They do not establish conformance or fitness for clinical use. Profile versions are manually maintained; this increment does not persist a profile identifier in the database, provide profile CRUD APIs, support user-defined rules, or implement profile inheritance. The `terminology` and `default` profiles currently enable the same categories. Only synthetic data should be used.
