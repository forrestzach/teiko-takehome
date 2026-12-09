"""The B cell question: melanoma males, responders, time 0, all sample and treatment types."""
from b_cell_question import b_cell_average_from_csv, b_cell_average_from_db


def test_database_and_csv_give_the_same_answer(conn, raw):
    db_average, db_samples = b_cell_average_from_db(conn)
    csv_average, csv_samples = b_cell_average_from_csv(raw)
    assert db_samples == csv_samples == 485
    assert round(db_average, 2) == round(csv_average, 2) == 10206.15
