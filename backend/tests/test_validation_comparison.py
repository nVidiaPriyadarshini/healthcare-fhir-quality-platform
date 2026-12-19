from app.quality import compare_validation_profiles


def synthetic_patient():
    return {
        "resourceType": "Patient",
        "id": "comparison-patient",
        "name": [{"family": "Synthetic"}],
        "gender": "unknown",
        "birthDate": "2099-01-01",
    }


def test_comparison_reports_profile_specific_diagnostics_and_score_deltas():
    result = compare_validation_profiles(
        synthetic_patient(), "structural", "default", set()
    )

    assert result["resource"] == {
        "resourceType": "Patient", "id": "comparison-patient"
    }
    assert result["baseline"]["profile"]["name"] == "structural"
    assert result["comparison"]["profile"]["name"] == "default"
    assert [issue["code"] for issue in result["diagnostic_changes"]["added"]] == [
        "future-patient-birthdate"
    ]
    assert result["diagnostic_changes"]["removed"] == []
    assert result["diagnostic_changes"]["unchanged"] == []
    assert result["score_comparison"]["baseline"] == result["baseline"]["score"]
    assert result["score_comparison"]["comparison"] == result["comparison"]["score"]
    assert result["score_comparison"]["delta"] == (
        result["comparison"]["score"] - result["baseline"]["score"]
    )
    assert result["validity_changed"] is True
    assert result["validity"] == {"baseline": True, "comparison": False}
    assert "not a clinical risk estimate" in result["interpretation"]


def test_comparison_keeps_shared_diagnostics_separate_from_added_and_removed():
    resource = {
        "resourceType": "Patient",
        "gender": "invalid",
        "birthDate": "2099-01-01",
    }
    result = compare_validation_profiles(resource, "structural", "semantic")
    unchanged = {issue["code"] for issue in result["diagnostic_changes"]["unchanged"]}
    added = {issue["code"] for issue in result["diagnostic_changes"]["added"]}
    assert unchanged == {"invalid-gender", "missing-required-data"}
    assert added == {"future-patient-birthdate"}
    assert result["diagnostic_changes"]["removed"] == []


def test_comparison_rejects_identical_profiles():
    try:
        compare_validation_profiles(synthetic_patient(), "default", "default")
    except ValueError as exc:
        assert "must be different" in str(exc)
    else:
        raise AssertionError("Identical profiles should not be compared")
