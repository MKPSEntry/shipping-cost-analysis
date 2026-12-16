"""
Check that cleaning recovers the correct values from deliberately messy data.

Run from the project root:  python -m pytest
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import clean_data  # noqa: E402
import generate_raw_data  # noqa: E402


def _run(seed=1, n_orders=4000):
    raw_sales, raw_courier, truth = generate_raw_data.generate(seed=seed, n_orders=n_orders)
    orders, log = clean_data.clean(raw_sales, raw_courier)
    return raw_sales, raw_courier, truth, orders, log


def test_raw_data_really_is_messy():
    raw_sales, raw_courier, _, _, _ = _run()
    assert raw_sales.duplicated().any() and raw_courier.duplicated().any()
    assert raw_sales.isna().any().any() and raw_courier.isna().any().any()
    assert raw_sales["customer_type"].nunique() > 5


def test_clean_data_has_no_duplicates_or_blanks():
    *_, orders, _ = _run()
    assert not orders.isna().any().any()
    assert orders["order_id"].is_unique
    assert not orders.duplicated().any()
    assert orders["customer_type"].nunique() == 5
    assert orders["courier"].nunique() == 3
    assert (orders["order_value"] > 0).all()
    assert (orders["courier_postage_charge"] > 0).all()


def test_cleaned_values_match_the_truth():
    _, _, truth, orders, _ = _run()
    merged = orders.merge(truth, on="order_id", suffixes=("", "_true"), validate="one_to_one")
    assert len(merged) == len(orders), "cleaning invented orders that don't exist"
    assert (merged["customer_type"] == merged["customer_type_true"]).all()
    assert (merged["courier"] == merged["courier_true"]).all()
    assert (merged["order_date"] == merged["order_date_true"]).all()
    for col in ["order_value", "customer_postage_charge", "courier_postage_charge"]:
        assert np.allclose(merged[col], merged[f"{col}_true"]), col


def test_cleaning_keeps_most_orders_and_logs_everything():
    raw_sales, _, _, orders, log = _run()
    assert len(orders) / len(raw_sales.drop_duplicates()) > 0.95
    assert {"sales", "courier", "join"} <= set(log["dataset"])
    assert (log["rows affected"] >= 0).all()


def test_unknown_labels_raise_an_error():
    raw_sales, raw_courier, _ = generate_raw_data.generate(seed=2, n_orders=500)
    raw_sales.loc[raw_sales.index[0], "customer_type"] = "Mystery Customer"
    try:
        clean_data.clean(raw_sales, raw_courier)
    except ValueError as err:
        assert "Unrecognised customer type" in str(err)
    else:
        raise AssertionError("an unknown label should stop the pipeline")
