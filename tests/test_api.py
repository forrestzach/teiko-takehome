"""The dashboard API: live queries, filters that change results, and clear errors."""
import pytest

from load_data import POPULATIONS


def test_summary_matches_csv(client, raw):
    body = client.get("/api/summary").json()
    assert body["projects"] == raw["project"].nunique()
    assert body["subjects"] == raw["subject"].nunique()
    assert body["samples"] == len(raw)
    assert body["cells"] == int(raw[POPULATIONS].sum().sum())


def test_options_come_from_the_database(client, raw):
    body = client.get("/api/options").json()
    assert body["condition"] == sorted(raw["condition"].unique())
    assert body["time"] == sorted(raw["time_from_treatment_start"].unique())
    assert body["population"] == POPULATIONS


def test_frequencies_unfiltered_and_paged(client):
    first = client.get("/api/frequencies", params={"page_size": 25}).json()
    second = client.get("/api/frequencies", params={"page": 2, "page_size": 25}).json()
    assert first["total"] == 52500
    assert len(first["rows"]) == 25
    assert first["rows"][0]["sample"] == "sample00000"
    assert second["rows"][0]["sample"] == "sample00005"


@pytest.mark.parametrize(
    "params, column, value",
    [
        ({"sample_type": "WB"}, "sample_type", "WB"),
        ({"time": 14}, "time_from_treatment_start", 14),
        ({"condition": "healthy"}, "condition", "healthy"),
        ({"project": "prj2"}, "project", "prj2"),
    ],
)
def test_frequency_filters_match_pandas(client, raw, params, column, value):
    body = client.get("/api/frequencies", params=params).json()
    assert body["total"] == (raw[column] == value).sum() * len(POPULATIONS)


def test_frequency_search_and_population(client):
    body = client.get("/api/frequencies", params={"search": "00042", "population": "nk_cell"}).json()
    assert body["total"] == 1
    assert body["rows"][0]["sample"] == "sample00042"
    assert body["rows"][0]["population"] == "nk_cell"


def test_changing_a_filter_changes_part3(client, raw_percentages):
    base = {"condition": "melanoma", "treatment": "miraclib", "sample_type": "PBMC"}
    all_times = client.get("/api/response-comparison", params=base).json()
    day_14 = client.get("/api/response-comparison", params={**base, "time": 14}).json()

    df = raw_percentages
    cohort = df[(df["condition"] == "melanoma") & (df["treatment"] == "miraclib") & (df["sample_type"] == "PBMC")]
    assert all_times["n_samples"] == len(cohort)
    assert day_14["n_samples"] == (cohort["time_from_treatment_start"] == 14).sum()
    assert all_times["sample_level"] != day_14["sample_level"]
    assert len(all_times["boxplot"]) == len(POPULATIONS)


def test_changing_a_filter_changes_part4(client, raw):
    base = {"condition": "melanoma", "treatment": "miraclib", "sample_type": "PBMC"}
    for time in [0, 7, 14]:
        body = client.get("/api/subsets", params={**base, "time": time}).json()
        expected = raw[
            (raw["condition"] == "melanoma") & (raw["treatment"] == "miraclib")
            & (raw["sample_type"] == "PBMC") & (raw["time_from_treatment_start"] == time)
        ]
        assert body["n_samples"] == len(expected)


def test_no_filters_means_all_data(client, raw):
    body = client.get("/api/subsets").json()
    assert body["n_samples"] == len(raw)


def test_unknown_filter_value_is_a_clear_error(client):
    response = client.get("/api/subsets", params={"condition": "flu"})
    assert response.status_code == 400
    assert "Unknown condition 'flu'" in response.json()["detail"]


def test_no_responders_returns_a_message(client):
    body = client.get("/api/response-comparison", params={"treatment": "none"}).json()
    assert body["message"]
    assert body["sample_level"] == []


def test_filters_matching_nothing_return_empty_results(client):
    # Healthy subjects are never treated with miraclib.
    body = client.get("/api/subsets", params={"condition": "healthy", "treatment": "miraclib"}).json()
    assert body["n_samples"] == 0
    assert body["samples"] == []
