from app.regression import run_validation_regression
from app.regression_corpus import REGRESSION_CORPUS, REGRESSION_CORPUS_VERSION


def test_built_in_corpus_is_versioned_and_contains_synthetic_cases():
    assert REGRESSION_CORPUS_VERSION == "1.0.0"
    assert len(REGRESSION_CORPUS) == 4
    assert all(item["id"].startswith("regression-") for item in REGRESSION_CORPUS)


def test_regression_report_classifies_profile_impact():
    result = run_validation_regression("structural", "default")
    assert result["resource_count"] == 4
    assert result["corpus_version"] == REGRESSION_CORPUS_VERSION
    assert result["summary"]["introduced_errors"] >= 1
    assert result["summary"]["introduced_warnings"] >= 1
    assert result["summary"]["regression_detected"] is True
    assert len(result["results"]) == 4
    assert "not a comparison of historical Git commits" in result["interpretation"]


def test_regression_can_compare_caller_supplied_synthetic_resources():
    resource = {
        "resourceType": "Patient",
        "id": "regression-custom-patient",
        "name": [{"family": "Synthetic"}],
        "gender": "unknown",
        "birthDate": "2099-01-01",
    }
    result = run_validation_regression("structural", "default", [resource])
    assert result["corpus_version"] == "caller-supplied"
    assert result["resource_count"] == 1
    assert result["summary"]["validity_flips"] == 1


def test_regression_rejects_same_profiles_and_invalid_corpus():
    for args in [
        ("default", "default", None),
        ("structural", "default", []),
        ("structural", "default", [None]),
    ]:
        try:
            run_validation_regression(*args)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid regression input should be rejected")
