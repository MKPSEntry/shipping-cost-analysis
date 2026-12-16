"""
Clean the raw sales and courier extracts and join them into one analysis dataset.

Reads   data/raw/raw_sales.csv and data/raw/raw_courier_costs.csv
Writes  data/clean/clean_orders.csv   one row per order, with the postage charged and the courier cost
        data/clean/cleaning_log.csv   every fault found, how many rows it touched, and what was done

Every rule is logged, so the cleaning can be reviewed and challenged. Where a value
cannot be recovered (a blank charge, say) the row is removed rather than guessed.

Run from the project root:  python src/clean_data.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"

# Lower-case, trimmed label (with "-" treated as a space) -> standard label
CUSTOMER_TYPES = {
    "online shop": "Online Shop",
    "trade": "Trade",
    "volunteer run shop": "Volunteer-run Shop",
    "external retailer": "External Retailer",
    "independent shop": "Independent Shop",
}
COURIERS = {"Courier A", "Courier B", "Courier C"}


def _log(log, dataset, issue, rows, action):
    log.append({"dataset": dataset, "issue": issue, "rows affected": int(rows), "action": action})


def clean_sales(raw, log):
    sales = raw.copy()

    # 1. Exact duplicate rows: the same order exported twice
    n = sales.duplicated().sum()
    sales = sales.drop_duplicates()
    _log(log, "sales", "Exact duplicate rows", n, "Removed")

    # 2. Customer type spelling, case and spacing
    key = sales["customer_type"].str.strip().str.lower().str.replace("-", " ", regex=False)
    standard = key.map(CUSTOMER_TYPES)
    if standard.isna().sum() != sales["customer_type"].isna().sum():
        unknown = sorted(set(sales.loc[standard.isna() & sales["customer_type"].notna(), "customer_type"]))
        raise ValueError(f"Unrecognised customer type labels: {unknown}")
    n = (sales["customer_type"].notna() & (sales["customer_type"] != standard)).sum()
    sales["customer_type"] = standard
    _log(log, "sales", "Inconsistent customer type labels", n, "Standardised to 5 types")

    # 3. Order value stored as text, sometimes with a currency symbol
    text = sales["order_value"].astype(str)
    n = text.str.contains("£", regex=False).sum()
    sales["order_value"] = pd.to_numeric(
        text.str.replace("£", "", regex=False).str.replace(",", "", regex=False)
    )
    _log(log, "sales", "Order value stored as text with £", n, "Converted to numbers")

    # 4. Impossible order values (zero or negative)
    n = (sales["order_value"] <= 0).sum()
    sales = sales[sales["order_value"] > 0]
    _log(log, "sales", "Order value zero or negative", n, "Removed")

    # 5. Mixed date formats (YYYY-MM-DD and DD/MM/YYYY)
    iso = pd.to_datetime(sales["order_date"], format="%Y-%m-%d", errors="coerce")
    uk = pd.to_datetime(sales["order_date"], format="%d/%m/%Y", errors="coerce")
    sales["order_date"] = iso.fillna(uk)
    if sales["order_date"].isna().any():
        raise ValueError("Some order dates are in an unrecognised format")
    _log(log, "sales", "Dates in DD/MM/YYYY format", uk.notna().sum(), "Converted to real dates")

    # 6. Blanks. A missing value can't be reliably filled in (a blank charge could be
    #    free postage or a data fault), so these rows are removed, not guessed.
    n = sales["customer_type"].isna().sum()
    sales = sales.dropna(subset=["customer_type"])
    _log(log, "sales", "Blank customer type", n, "Removed (cannot be assigned to a group)")

    n = sales["customer_postage_charge"].isna().sum()
    sales = sales.dropna(subset=["customer_postage_charge"])
    _log(log, "sales", "Blank postage charge", n, "Removed (free postage vs missing is unknowable)")

    if not sales["order_id"].is_unique:
        raise ValueError("Repeated order IDs remain in the sales data")
    return sales


def clean_courier(raw, log):
    courier = raw.copy()

    # 1. Exact duplicate rows from the courier export
    n = courier.duplicated().sum()
    courier = courier.drop_duplicates()
    _log(log, "courier", "Exact duplicate rows", n, "Removed")

    # 2. Courier name spelling, case and spacing ("courier  a", "COURIER B ")
    name = courier["courier"].str.strip().str.replace(r"\s+", " ", regex=True).str.title()
    n = (courier["courier"] != name).sum()
    courier["courier"] = name
    if not set(courier["courier"]) <= COURIERS:
        raise ValueError(f"Unrecognised courier labels: {sorted(set(courier['courier']) - COURIERS)}")
    _log(log, "courier", "Inconsistent courier labels", n, "Standardised to 3 couriers")

    # 3. Blank courier charges
    n = courier["courier_postage_charge"].isna().sum()
    courier = courier.dropna(subset=["courier_postage_charge"])
    _log(log, "courier", "Blank courier charge", n, "Removed")

    # 4. Zero charges: label created but never scanned, so the courier did not bill for it.
    #    No parcel moved at that price, so they would distort the cost comparison.
    n = (courier["courier_postage_charge"] == 0).sum()
    courier = courier[courier["courier_postage_charge"] > 0]
    _log(log, "courier", "Zero charge (label never scanned)", n, "Removed from cost comparison")

    courier["ship_date"] = pd.to_datetime(courier["ship_date"], format="%Y-%m-%d")

    if not courier["order_id"].is_unique:
        raise ValueError("Repeated order IDs remain in the courier data")
    return courier


def join_orders(sales, courier, log):
    """Inner join on order ID. Orders found in only one source can't be compared, so they
    are excluded, and the counts are logged. validate='one_to_one' raises an error if any
    order appears twice, which protects against silently inflating totals."""
    check = sales.merge(courier, on="order_id", how="outer", indicator=True)
    _log(log, "join", "Orders with no usable courier cost",
         (check["_merge"] == "left_only").sum(), "Excluded from analysis")
    _log(log, "join", "Courier rows with no matching order",
         (check["_merge"] == "right_only").sum(), "Excluded from analysis")

    orders = sales.merge(courier, on="order_id", how="inner", validate="one_to_one")

    # Sanity checks on the joined data
    if not (orders["ship_date"] >= orders["order_date"]).all():
        raise ValueError("Some orders shipped before they were ordered")
    if orders.isna().any().any():
        raise ValueError("Blanks remain in the joined data")
    return orders.sort_values("order_id").reset_index(drop=True)


def clean(raw_sales, raw_courier):
    """Clean both extracts and join them. Returns (orders, log as a DataFrame)."""
    log = []
    sales = clean_sales(raw_sales, log)
    courier = clean_courier(raw_courier, log)
    orders = join_orders(sales, courier, log)
    return orders, pd.DataFrame(log)


def main():
    raw_sales = pd.read_csv(RAW_DIR / "raw_sales.csv")
    raw_courier = pd.read_csv(RAW_DIR / "raw_courier_costs.csv")
    orders, log = clean(raw_sales, raw_courier)

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    orders.to_csv(CLEAN_DIR / "clean_orders.csv", index=False)
    log.to_csv(CLEAN_DIR / "cleaning_log.csv", index=False)

    distinct = len(raw_sales.drop_duplicates())
    print(log.to_string(index=False))
    print(f"\nKept {len(orders):,} of {distinct:,} distinct sales orders ({len(orders) / distinct:.1%}).")


if __name__ == "__main__":
    main()
