# Validation regression and change impact (v1.2)

The regression framework compares two existing local validation profiles against a versioned synthetic corpus. It reports resource-level diagnostic changes, newly introduced and resolved errors/warnings, validity flips, and score deltas.

## API

- `GET /api/v1/regression/corpus` returns the built-in corpus version and resource identifiers.
- `POST /api/v1/regression?baseline_profile=structural&comparison_profile=default` runs the built-in corpus.
- A caller may instead send `{"resources":[...]} ` with a non-empty array of synthetic FHIR resource objects to compare a controlled test set.

The report includes:
- introduced/resolved errors and warnings;
- resource-level validity changes;
- average quality-score delta;
- full profile comparison results for each corpus resource.

## Dashboard

The React dashboard includes:
- a read-only view of effective rule configuration and catalogue versions from v1.1;
- a regression-suite action using the currently selected baseline and comparison profiles;
- a summary of introduced/resolved errors, validity flips and average score delta;
- a visible **Synthetic regression scenarios** notice listing the four built-in fictional cases and identifying intentionally invalid examples (including the future-dated Patient) as demonstrations, not live patient-data findings.

The dashboard does not edit deployment configuration. Rule overrides remain managed through the trusted backend `FHIR_RULE_OVERRIDES` environment variable.

## Interpretation and limitations

This release compares the current behaviour of two local profiles over a repeatable corpus. It is **not** a historical Git-commit-to-commit rule comparison, an automatic CI release gate, or a clinical risk assessment. Newly introduced errors are potential validation regressions and require rule-owner review. Score deltas reflect local rule selection.

The default corpus is fictional and versioned independently from the rule catalogue. Caller-supplied resources must be synthetic; never send PHI. The corpus is intentionally small and is not a complete FHIR R4 conformance suite.
