# Version 0.2 — Observation code/unit consistency rule

## Purpose
This increment adds one semantic-quality check to the existing Python quality engine without changing FastAPI routes, SQLAlchemy models, persistence, React, or deployment topology.

## Implemented rule
The OBSERVATION_CODE_UNIT_RULES registry in backend/app/quality.py maps a coding system URI and code to an expected UCUM unit code. The initial entry is:

| Coding system | Code | Meaning | Expected UCUM unit |
|---|---|---|---|
| http://loinc.org | 8867-4 | Heart rate | /min |

For a configured Observation code with valueQuantity, the engine checks:
- valueQuantity.system equals http://unitsofmeasure.org
- valueQuantity.code equals /min

A mismatch or missing unit coding emits observation-code-unit-mismatch with severity warning. The consistency dimension becomes 80. The resource remains valid unless another error-severity rule fails.

The rule does not convert values, rewrite units, infer equivalence from display text, or make a clinical judgement. If recognized codings imply conflicting expected units, the check is skipped rather than guessed.

## Synthetic examples
- backend/sample-data/observation.json is the positive case (heart rate 72 with UCUM /min).
- backend/sample-data/observation-unit-mismatch.json is the negative case (heart rate 72 with UCUM mg/dL).

Both fixtures are fictional demonstration data.

## Verification
```bash
cd backend
pip install -r requirements.txt
pytest -q
```

The existing GitHub Actions workflow runs the backend Pytest suite and frontend production build for pushes and pull requests targeting main. The API contract remains unchanged.

## Scope and limitations
This is not a terminology server, full UCUM parser, complete LOINC mapping, FHIR profile validator, reference resolver, or clinical decision-support rule. It recognizes only explicitly configured code/unit pairs. A production rule set should be governed, versioned, profile-aware, and validated with domain experts and authoritative terminology services.
