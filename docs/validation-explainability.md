# Validation explainability and audit metadata (v0.8)

Every validation diagnostic retains its existing severity, code, and message fields and adds:

- `rule_id`: stable platform-owned identifier (FHIRQ-NNN), suitable for grouping and longitudinal analysis.
- `category`: core, references, semantics, terminology, or bundle.
- `rule_version`: version of the local diagnostic catalog that supplied the explanation and remediation text.
- `profile_name` and `profile_version`: the exact validation profile selected for the run.
- `explanation`: plain-language description of what triggered the diagnostic.
- `remediation`: suggested review or correction action; it does not modify submitted data.

The same metadata is present on standalone resource results, Bundle entry results, and the Bundle-level aggregated issue list. Existing diagnostic codes, severities, messages, result envelopes, endpoints, persistence schema, and validation profile selection remain unchanged.

## Catalog governance

The catalog is maintained in `backend/app/quality.py` as `DIAGNOSTIC_CATALOG`. New diagnostic codes must be added to the catalog in the same change. Automated tests check catalog completeness for representative resource and Bundle paths, uniqueness of rule IDs, required metadata, and metadata on emitted diagnostics. The catalog version is manually maintained and should be incremented when the meaning or guidance of catalog entries changes.

These identifiers and explanations are platform-owned metadata, not official HL7 rule identifiers or authoritative clinical guidance. Remediation text is advisory. This increment does not create an immutable event store, persist catalog/profile versions in database columns, provide regulatory audit compliance, or establish FHIR conformance. Clients that archive validation responses should retain returned profile metadata and each issue's rule_version alongside the result.

## Example

A diagnostic retains its legacy fields and also carries a rule ID, category, catalog version, explanation, and remediation. Severity remains the severity assigned by the executing check; it is not inferred from the catalog.
