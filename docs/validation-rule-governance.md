# Validation rule governance (v1.1)

The platform exposes its effective local rule catalogue through `GET /api/v1/rules`. The endpoint is read-only and reports the rule-configuration version, diagnostic-catalog version, stable platform rule IDs, categories, enabled state, and any severity override.

## Operator configuration

Rules are enabled by default. Operators may supply trusted deployment configuration through the `FHIR_RULE_OVERRIDES` environment variable. Its value must be a JSON object keyed by diagnostic code.

Disable a rule:

```json
{
  "future-patient-birthdate": {
    "enabled": false
  }
}
```

Change a diagnostic from advisory warning to error:

```json
{
  "observation-code-unit-mismatch": {
    "severity": "error"
  }
}
```

Both settings can be combined:

```json
{
  "future-patient-birthdate": {"enabled": false},
  "observation-code-unit-mismatch": {"severity": "error"}
}
```

Only known diagnostic codes are accepted. `enabled` must be a JSON boolean. `severity` may be `warning` or `error`. Unknown codes, malformed JSON, unsupported keys, and invalid values are rejected rather than silently ignored. Core resource/reference and Bundle-integrity rules are protected: they cannot be disabled or demoted to warnings. The catalogue exposes `can_disable` so clients can distinguish protected rules. An invalid deployment override causes validation to fail visibly and the governance endpoint to return HTTP 500.

## Runtime behaviour

- Disabled diagnostics are omitted before validity and quality scores are calculated.
- Severity overrides are applied before validity and scoring, so promoting a warning to an error can make a resource invalid.
- The existing named validation profiles still determine which rule categories are evaluated. An override does not cause a rule outside the selected profile to run.
- With no override configured, all existing rules retain their previous enabled state and severity.
- The API is read-only; changes are made through trusted deployment configuration and a deployment/restart, not through an unauthenticated mutation endpoint.
- Core resource/reference and Bundle-integrity rules cannot be disabled or demoted to warnings; this prevents configuration from bypassing essential processing invariants.

## Versioning and governance boundaries

The current rule configuration and diagnostic catalogue versions are both `1.0.0` for this v1.1 release. Bump the relevant version when changing the effective rule catalogue or its configuration contract. Keep changes reviewed and covered by regression tests.

These controls demonstrate local rule governance; they are not role-based access control, approval workflows, immutable audit logging, a terminology server, or regulatory compliance evidence. Rule severity is a platform policy choice, not a statement of clinical risk. Use synthetic data only; do not submit PHI.
