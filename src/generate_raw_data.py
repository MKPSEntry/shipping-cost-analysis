"""
Generate synthetic, deliberately messy shipping data for a postage cost analysis.

All names, rates, prices and volumes are invented. No real customer, courier or
organisation data is used.

The script creates two raw extracts, mimicking two systems linked by an order ID:

  data/raw/raw_sales.csv           12 months of orders and the postage each customer paid
  data/raw/raw_courier_costs.csv   what the courier charged for the same orders

Faults are built in while the data is created, the way they appear in real exports:
duplicates, blanks, inconsistent labels, mixed date formats, currency symbols stored
in text, impossible values, unscanned labels, cancelled orders and unmatched rows.
src/clean_data.py is the script that fixes them.

Run from the project root:  python src/generate_raw_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

SEED = 42
N_ORDERS = 20_000
START, END = "2025-09-01", "2026-08-31"

CUSTOMER_TYPES = ["Online Shop", "Trade", "Volunteer-run Shop", "External Retailer", "Independent Shop"]
TYPE_SHARE = [0.66, 0.15, 0.10, 0.05, 0.04]
MEDIAN_VALUE = {"Online Shop": 28, "Trade": 180, "Volunteer-run Shop": 120,
                "External Retailer": 150, "Independent Shop": 130}
SIGMA_VALUE = {"Online Shop": 0.65, "Trade": 0.6, "Volunteer-run Shop": 0.55,
               "External Retailer": 0.6, "Independent Shop": 0.55}

COURIER_BASE = {"Courier A": 3.20, "Courier B": 7.50, "Courier C": 1.10}
COURIER_PER_KG = {"Courier A": 0.55, "Courier B": 0.35, "Courier C": 0.10}


# ------------------------------------------------------------------ the underlying truth
def customer_charge(ctype, value, weight, rng):
    """What the customer pays for postage. Four groups pay at least what the courier
    costs; Independent Shop pays a low flat rate, so it is the one group that underpays."""
    if rng.random() < 0.02:  # occasional waived charge or promotion
        return 0.0
    if ctype == "Online Shop":
        return 0.0 if value >= 75 else (4.95 if weight <= 2 else 6.95)
    if ctype == "Trade":
        return 0.0 if value >= 400 else 7.50
    if ctype == "Volunteer-run Shop":
        return 0.0 if value >= 200 else 6.50
    if ctype == "External Retailer":
        return 7.95
    return 3.50  # Independent Shop


def pick_courier(ctype, value, weight, rng):
    if weight < 0.5 and value < 15 and rng.random() < 0.85:
        return "Courier C"  # light-letter service
    if weight > 15 or (ctype in ("Trade", "External Retailer", "Independent Shop")
                       and rng.random() < 0.35):
        return "Courier B"  # heavier or bulk parcels
    return "Courier A"


def build_truth(rng, n_orders):
    """One row per order with the correct values, before any faults are added."""
    days = pd.date_range(START, END, freq="D")
    month_weight = days.month.map(
        {9: 1.4, 10: 1.3, 11: 1.1, 12: 0.9, 1: 1.0, 2: 0.9,
         3: 1.0, 4: 0.9, 5: 0.9, 6: 0.8, 7: 0.7, 8: 0.8}
    ).to_numpy()
    weekday_weight = np.where(days.dayofweek >= 5, 0.3, 1.0)
    day_prob = month_weight * weekday_weight
    day_prob = day_prob / day_prob.sum()
    order_dates = pd.to_datetime(rng.choice(days, size=n_orders, p=day_prob))

    customer_type = rng.choice(CUSTOMER_TYPES, size=n_orders, p=TYPE_SHARE)
    order_value = np.array([
        rng.lognormal(np.log(MEDIAN_VALUE[t]), SIGMA_VALUE[t]) for t in customer_type
    ])
    order_value = np.clip(order_value, 4, 2500).round(2)

    # Parcel weight is hidden (not in the output) but drives courier cost
    weight_kg = 0.3 + order_value * 0.012 * rng.lognormal(0, 0.4, n_orders)

    cust_charge = np.array([
        customer_charge(t, v, w, rng) for t, v, w in zip(customer_type, order_value, weight_kg)
    ])
    courier = np.array([
        pick_courier(t, v, w, rng) for t, v, w in zip(customer_type, order_value, weight_kg)
    ])
    courier_cost = np.array([COURIER_BASE[c] + COURIER_PER_KG[c] * w for c, w in zip(courier, weight_kg)])
    courier_cost += rng.normal(0, 0.15, n_orders)
    courier_cost *= np.where(order_dates >= "2026-01-01", 1.04, 1.0)  # fuel surcharge from January
    courier_cost = np.clip(courier_cost, 0.8, None).round(2)

    ship_date = order_dates + pd.to_timedelta(rng.integers(0, 4, n_orders), unit="D")

    return pd.DataFrame({
        "order_id": [f"SO-{100001 + i}" for i in range(n_orders)],
        "order_date": order_dates,
        "ship_date": ship_date,
        "customer_type": customer_type,
        "order_value": order_value,
        "customer_postage_charge": cust_charge,
        "courier": courier,
        "courier_postage_charge": courier_cost,
    })


# ------------------------------------------------------------------ the faults
CUSTOMER_TYPE_VARIANTS = {
    "Online Shop": ["online shop", "ONLINE SHOP", " Online Shop", "Online shop "],
    "Trade": ["trade", "TRADE", "Trade "],
    "Volunteer-run Shop": ["Volunteer run Shop", "volunteer-run shop", "Volunteer-Run Shop "],
    "External Retailer": ["external retailer", "External retailer "],
    "Independent Shop": ["independent shop", "Independent Shop ", "INDEPENDENT SHOP"],
}


def make_sales_extract(truth, rng):
    raw = truth[["order_id", "order_date", "customer_type", "order_value",
                 "customer_postage_charge"]].copy()
    n = len(raw)

    def pick(rate):
        return rng.random(n) < rate

    # Inconsistent customer type spelling, case and spaces (~4%)
    mask = pick(0.04)
    raw.loc[mask, "customer_type"] = [
        rng.choice(CUSTOMER_TYPE_VARIANTS[t]) for t in raw.loc[mask, "customer_type"]
    ]

    # Mixed date formats: ~10% exported as DD/MM/YYYY
    raw["order_date"] = raw["order_date"].dt.strftime("%Y-%m-%d").astype(object)
    mask = pick(0.10)
    raw.loc[mask, "order_date"] = pd.to_datetime(raw.loc[mask, "order_date"]).dt.strftime("%d/%m/%Y")

    # Order values stored as text with a currency symbol (~2%)
    raw["order_value"] = raw["order_value"].astype(object)
    mask = pick(0.02)
    raw.loc[mask, "order_value"] = raw.loc[mask, "order_value"].map(lambda v: f"£{v:,.2f}")

    # Impossible order values: zero or negative (~0.2%)
    mask = pick(0.002)
    raw.loc[mask, "order_value"] = rng.choice([0, -12.5, -3.0], size=mask.sum())

    # Blank postage charge (~0.5%) and blank customer type (~0.3%)
    raw.loc[pick(0.005), "customer_postage_charge"] = np.nan
    raw.loc[pick(0.003), "customer_type"] = np.nan

    # Exact duplicate rows (~0.4%)
    dupes = raw.sample(frac=0.004, random_state=int(rng.integers(1_000_000)))
    return pd.concat([raw, dupes]).sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)


def make_courier_extract(truth, rng):
    raw = truth[["order_id", "ship_date", "courier", "courier_postage_charge"]].copy()
    raw["ship_date"] = raw["ship_date"].dt.strftime("%Y-%m-%d")

    def pick(rate):
        return rng.random(len(raw)) < rate

    # Courier names with inconsistent case and spacing (~3%)
    mask = pick(0.03)
    raw.loc[mask, "courier"] = [
        rng.choice([c.lower(), c.upper(), c + " ", c.replace(" ", "  ")])
        for c in raw.loc[mask, "courier"]
    ]

    # Labels never scanned: the courier did not charge, cost recorded as 0 (~1%)
    raw.loc[pick(0.01), "courier_postage_charge"] = 0.0

    # Blank courier charges (~0.2%)
    raw.loc[pick(0.002), "courier_postage_charge"] = np.nan

    # Orders with no courier record, e.g. cancelled before shipping (~0.5%)
    raw = raw[~pick(0.005)]

    # Courier rows for orders that are not in the sales extract (~0.2%)
    orphans = raw.sample(frac=0.002, random_state=int(rng.integers(1_000_000))).copy()
    orphans["order_id"] = [f"SO-{900000 + i}" for i in range(len(orphans))]
    raw = pd.concat([raw, orphans])

    # Duplicate rows from the courier export (~0.3%)
    dupes = raw.sample(frac=0.003, random_state=int(rng.integers(1_000_000)))
    return pd.concat([raw, dupes]).sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)


def generate(seed=SEED, n_orders=N_ORDERS):
    """Return (raw_sales, raw_courier, truth). `truth` holds the correct values and is
    only used by the tests to check that cleaning recovers them."""
    rng = np.random.default_rng(seed)
    truth = build_truth(rng, n_orders)
    return make_sales_extract(truth, rng), make_courier_extract(truth, rng), truth


def main():
    raw_sales, raw_courier, _ = generate()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_sales.to_csv(RAW_DIR / "raw_sales.csv", index=False)
    raw_courier.to_csv(RAW_DIR / "raw_courier_costs.csv", index=False)
    print(f"raw_sales.csv:          {len(raw_sales):,} rows")
    print(f"raw_courier_costs.csv:  {len(raw_courier):,} rows")


if __name__ == "__main__":
    main()
