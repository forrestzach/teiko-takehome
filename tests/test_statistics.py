"""Part 3: responders vs non-responders."""
import pytest
from scipy.stats import mannwhitneyu

from analysis import statistics
from load_data import POPULATIONS


@pytest.fixture
def expected_cohort(raw_percentages):
    """The Part 3 cohort selected with pandas straight from the CSV."""
    df = raw_percentages
    return df[
        (df["condition"] == "melanoma")
        & (df["treatment"] == "miraclib")
        & (df["sample_type"] == "PBMC")
        & df["response"].notna()
    ]


def test_cohort_contains_exactly_the_right_samples(conn, expected_cohort):
    cohort = statistics.get_response_cohort(conn, statistics.DEFAULT_FILTERS)
    assert set(cohort["sample"]) == set(expected_cohort["sample"])
    assert set(cohort["response"]) == {"yes", "no"}


def test_p_values_match_scipy_on_csv_data(conn, expected_cohort):
    result = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)
    stats = result["sample_level"].set_index("population")
    for population in POPULATIONS:
        yes = expected_cohort.loc[expected_cohort["response"] == "yes", population]
        no = expected_cohort.loc[expected_cohort["response"] == "no", population]
        expected_p = mannwhitneyu(yes, no, alternative="two-sided").pvalue
        assert stats.loc[population, "p_value"] == pytest.approx(expected_p, rel=1e-9)
        assert stats.loc[population, "n_responders"] == len(yes)
        assert stats.loc[population, "n_non_responders"] == len(no)


def test_adjusted_p_values_are_never_smaller(conn):
    result = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)
    for level in ["sample_level", "subject_level"]:
        stats = result[level]
        assert (stats["p_adjusted"] >= stats["p_value"] - 1e-12).all()


def test_subject_level_counts_each_patient_once(conn, expected_cohort):
    result = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)
    stats = result["subject_level"]
    expected = expected_cohort.drop_duplicates("subject")["response"].value_counts()
    assert (stats["n_responders"] == expected["yes"]).all()
    assert (stats["n_non_responders"] == expected["no"]).all()


def test_by_time_covers_each_time_point(conn, expected_cohort):
    by_time = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)["by_time"]
    assert sorted(by_time["time"].unique()) == sorted(expected_cohort["time_from_treatment_start"].unique())
    assert (by_time.groupby("time").size() == len(POPULATIONS)).all()


def test_baseline_p_values_match_scipy_on_csv_data(conn, expected_cohort):
    """Day 0 (before treatment) results, checked independently against the CSV."""
    by_time = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)["by_time"]
    baseline = by_time[by_time["time"] == 0].set_index("population")
    day0 = expected_cohort[expected_cohort["time_from_treatment_start"] == 0]
    for population in POPULATIONS:
        yes = day0.loc[day0["response"] == "yes", population]
        no = day0.loc[day0["response"] == "no", population]
        expected_p = mannwhitneyu(yes, no, alternative="two-sided").pvalue
        assert baseline.loc[population, "p_value"] == pytest.approx(expected_p, rel=1e-9)
        assert baseline.loc[population, "n_responders"] == len(yes)


def test_model_is_scored_with_cross_validation(conn):
    model = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)["model"]
    assert model["cv_folds"] == len(model["auc_scores"]) == 5
    assert 0 <= model["auc_mean"] <= 1
    assert [c["population"] for c in model["coefficients"]] == POPULATIONS


def test_filters_with_no_responders_explain_why(conn):
    result = statistics.run_response_analysis(conn, {"treatment": "none"})
    assert result["message"] is not None
    assert result["boxplot"] == []
    assert result["model"] is None
