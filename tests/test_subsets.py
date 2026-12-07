"""Part 4: subset queries, checked against pandas for the assignment's subset and another one."""
import pytest

from analysis import subsets


def expected_counts(raw, condition, treatment, sample_type, time):
    df = raw[
        (raw["condition"] == condition)
        & (raw["treatment"] == treatment)
        & (raw["sample_type"] == sample_type)
        & (raw["time_from_treatment_start"] == time)
    ]
    subjects = df.drop_duplicates("subject")
    return {
        "n_samples": len(df),
        "per_project": df["project"].value_counts().to_dict(),
        "per_response": subjects["response"].map({"yes": "responder", "no": "non-responder"})
        .value_counts().to_dict(),
        "per_sex": subjects["sex"].map({"M": "male", "F": "female"}).value_counts().to_dict(),
    }


@pytest.mark.parametrize(
    "filters",
    [
        subsets.DEFAULT_FILTERS,  # the assignment's question
        {"condition": "melanoma", "treatment": "phauximab", "sample_type": "WB", "time": 14},
    ],
)
def test_subset_counts_match_pandas(conn, raw, filters):
    result = subsets.run_subset_analysis(conn, filters)
    expected = expected_counts(raw, **filters)

    assert len(result["samples"]) == expected["n_samples"]
    assert dict(zip(result["samples_per_project"]["project"], result["samples_per_project"]["n_samples"])) \
        == expected["per_project"]
    assert dict(zip(result["subjects_per_response"]["response"], result["subjects_per_response"]["n_subjects"])) \
        == expected["per_response"]
    assert dict(zip(result["subjects_per_sex"]["sex"], result["subjects_per_sex"]["n_subjects"])) \
        == expected["per_sex"]


def test_assignment_subset_totals(conn):
    result = subsets.run_subset_analysis(conn, subsets.DEFAULT_FILTERS)
    assert len(result["samples"]) == 656
    assert result["subjects_per_response"]["n_subjects"].sum() == 656
    assert result["subjects_per_sex"]["n_subjects"].sum() == 656
