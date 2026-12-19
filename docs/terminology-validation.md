# Version 0.6 — local terminology-aware Observation checks

## Scope

Version 0.6 extends the existing Python quality engine with a small, local, configurable terminology registry. It runs through the existing standalone resource and collection Bundle validation flows. No API routes, persistence schema, frontend, Docker services, or CI workflow changes are introduced.

## Local registry

The initial registry contains one reviewed synthetic-demo mapping:

| Coding system | Code | Display label | Expected UCUM unit |
|---|---|---|---|
| `http://loinc.org` | `8867-4` | Heart rate | `/min` |

The registry is represented by `OBSERVATION_TERMINOLOGY_REGISTRY` in `backend/app/quality.py`, keyed by the pair `(system URI, code)`. Each entry contains a display label and expected UCUM unit. `KNOWN_OBSERVATION_CODE_SYSTEMS` identifies systems for which the starter has a local code list.

New entries should be added only after terminology/domain review. The current registry is intentionally tiny and is not downloaded from, synchronized with, or authoritative for any external terminology server.

## Diagnostics

| Condition | Diagnostic | Severity | Effect on valid |
|---|---|---|---|
| Known code with expected UCUM system and code | None | — | No change |
| Known code with incompatible/missing unit code or system | `observation-code-unit-mismatch` | Warning | Remains valid |
| Unknown code in a locally recognized system | `unknown-observation-code` | Warning | Remains valid |
| Coding system not covered by the local registry | `unknown-observation-code-system` | Warning | Remains valid |
| Coding lacks system or code | `incomplete-observation-coding` | Warning | Remains valid |

Unknown terminology is deliberately advisory: absence from this small local registry does not prove that a code is invalid. The engine does not reject a resource solely because its code or system is not represented locally. Existing numeric quantity checks and other v0.5 rules continue to run.

## Synthetic test coverage

`backend/tests/test_terminology.py` covers a registered code/unit pair, an unknown code in a known system, an uncovered system, incomplete coding, a known code with a mismatched UCUM unit, and an in-memory registry extension. Tests use fictional data only.

## Limitations

This is not full terminology validation, a FHIR ValueSet binding validator, a CodeSystem content validator, a UCUM parser, a terminology service integration, or clinical decision support. It does not validate display strings, infer equivalence, convert units, establish clinical plausibility, or automatically correct submitted data. The local registry is incomplete by design. Use only synthetic records; do not submit PHI or rely on these checks for clinical decisions.
