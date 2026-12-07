"""Part 2: the relative frequency summary table."""
import pandas as pd
import pytest

from analysis.frequencies import count_frequency_rows, get_frequency_table
from load_data import POPULATIONS


@pytest.fixture(scope="module")
def table(db_path):
    from analysis.db import connect

    conn = connect(db_path)
    yield get_frequency_table(conn)
    conn.close()


def test_columns_are_exactly_as_specified(table):
    assert list(table.columns) == ["sample", "total_count", "population", "count", "percentage"]


def test_one_row_per_sample_and_population(table, raw):
    assert len(table) == len(raw) * len(POPULATIONS) == 52500
    assert (table.groupby("sample").size() == len(POPULATIONS)).all()


def test_percentages_sum_to_100_per_sample(table):
    sums = table.groupby("sample")["percentage"].sum()
    assert sums.round(9).eq(100).all()


def test_total_count_is_the_row_sum_from_the_csv(table, raw):
    expected = raw.set_index("sample")[POPULATIONS].sum(axis=1)
    actual = table.groupby("sample")["total_count"].first()
    pd.testing.assert_series_equal(actual.sort_index(), expected.sort_index(), check_names=False)


def test_every_percentage_matches_pandas(table, raw_percentages):
    expected = raw_percentages.melt(
        id_vars="sample", value_vars=POPULATIONS, var_name="population", value_name="expected"
    )
    merged = table.merge(expected, on=["sample", "population"])
    assert len(merged) == len(table)
    assert (merged["percentage"] - merged["expected"]).abs().max() < 1e-9


def test_worked_example(table):
    row = table[(table["sample"] == "sample00000") & (table["population"] == "b_cell")].iloc[0]
    assert row["total_count"] == 93214
    assert row["count"] == 10908
    assert round(row["percentage"], 2) == 11.70


def test_filtering_does_not_change_percentages(conn):
    """Filtering to one population must keep each sample's full total (not re-total the subset)."""
    filtered = get_frequency_table(conn, {"population": "b_cell", "search": "sample00000"})
    assert len(filtered) == 1
    assert filtered.iloc[0]["total_count"] == 93214
    assert round(filtered.iloc[0]["percentage"], 2) == 11.70


def test_paging_and_count(conn):
    page_two = get_frequency_table(conn, limit=5, offset=5)
    assert list(page_two["sample"]) == ["sample00001"] * 5
    assert count_frequency_rows(conn) == 52500
    assert count_frequency_rows(conn, {"population": "monocyte"}) == 10500
