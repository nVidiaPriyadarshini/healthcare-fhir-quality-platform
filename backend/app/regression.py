"""Deterministic regression and profile-change impact analysis."""
from typing import Any

from .quality import compare_validation_profiles
from .regression_corpus import REGRESSION_CORPUS, REGRESSION_CORPUS_VERSION


def run_validation_regression(
    baseline_profile: str = "structural",
    comparison_profile: str = "default",
    resources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare two local validation profiles across a fixed synthetic corpus."""
    if baseline_profile == comparison_profile:
        raise ValueError("baseline_profile and comparison_profile must be different")
    corpus = REGRESSION_CORPUS if resources is None else resources
    if not isinstance(corpus, list) or not corpus:
        raise ValueError("resources must be a non-empty array")
    if any(not isinstance(resource, dict) for resource in corpus):
        raise ValueError("Every regression resource must be a JSON object")

    references = {
        (resource.get("resourceType"), resource.get("id"))
        for resource in corpus
        if isinstance(resource.get("resourceType"), str)
        and isinstance(resource.get("id"), str)
        and resource.get("id")
    }
    comparisons = [
        compare_validation_profiles(resource, baseline_profile, comparison_profile, references)
        for resource in corpus
    ]

    def severity_codes(items: list[dict[str, Any]], severity: str) -> set[tuple[str, str]]:
        return {
            (issue.get("code", ""), issue.get("message", ""))
            for issue in items
            if issue.get("severity") == severity
        }

    introduced_errors = []
    resolved_errors = []
    introduced_warnings = []
    resolved_warnings = []
    score_deltas = []
    validity_flips = []
    for item in comparisons:
        before = item["baseline"]["issues"]
        after = item["comparison"]["issues"]
        resource_id = item["resource"].get("id")
        for code, message in sorted(severity_codes(after, "error") - severity_codes(before, "error")):
            introduced_errors.append({"resource_id": resource_id, "code": code, "message": message})
        for code, message in sorted(severity_codes(before, "error") - severity_codes(after, "error")):
            resolved_errors.append({"resource_id": resource_id, "code": code, "message": message})
        for code, message in sorted(severity_codes(after, "warning") - severity_codes(before, "warning")):
            introduced_warnings.append({"resource_id": resource_id, "code": code, "message": message})
        for code, message in sorted(severity_codes(before, "warning") - severity_codes(after, "warning")):
            resolved_warnings.append({"resource_id": resource_id, "code": code, "message": message})
        score_deltas.append(item["score_comparison"]["delta"])
        if item["validity_changed"]:
            validity_flips.append({
                "resource_id": resource_id,
                "baseline_valid": item["validity"]["baseline"],
                "comparison_valid": item["validity"]["comparison"],
            })

    return {
        "corpus_version": REGRESSION_CORPUS_VERSION if resources is None else "caller-supplied",
        "resource_count": len(comparisons),
        "baseline_profile": baseline_profile,
        "comparison_profile": comparison_profile,
        "summary": {
            "introduced_errors": len(introduced_errors),
            "resolved_errors": len(resolved_errors),
            "introduced_warnings": len(introduced_warnings),
            "resolved_warnings": len(resolved_warnings),
            "validity_flips": len(validity_flips),
            "average_score_delta": round(sum(score_deltas) / len(score_deltas), 2),
            "regression_detected": bool(introduced_errors),
        },
        "impact": {
            "introduced_errors": introduced_errors,
            "resolved_errors": resolved_errors,
            "introduced_warnings": introduced_warnings,
            "resolved_warnings": resolved_warnings,
            "validity_flips": validity_flips,
        },
        "results": comparisons,
        "interpretation": (
            "This report compares the selected local validation profiles over a synthetic "
            "regression corpus. Newly introduced errors are potential validation regressions; "
            "they require rule-owner review. Score changes are rule-selection effects, not "
            "clinical risk estimates. This is not a comparison of historical Git commits."
        ),
    }
