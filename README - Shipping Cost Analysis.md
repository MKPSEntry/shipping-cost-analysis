# Postage Cost Analysis

Does what we charge customers for postage cover what the courier charges us? This project cleans two messy data extracts, joins them, compares postage charged with courier cost across five customer types, and models what it would take to fix the one group that loses money.

> **All data is synthetic.** Customer types, couriers, prices and volumes are invented. The project follows the structure of a real analysis I completed, rebuilt here in Python so it can be shared publicly. No real figures are used.

## Headline Results

- Postage brings in about **£16,900 more than the couriers charge** across 19,447 orders.
- **Independent Shop is the only customer type that loses money** on postage, at about **£2.38 per order** (£1,894 over the year).
- Online Shop earns most of the surplus (£14,061) because it has by far the most orders.
- Break-even for Independent Shop is a flat rate of about **£5.95**, up from £3.50 (a 70% rise). The notebook models what happens if some customers leave after a price rise.
- **Courier B** costs more than customers pay (about -£2.37 per order), which points towards testing a weight-based charge.

Because the data is synthetic, these numbers show the method rather than a real-world result.

## Project Structure

```
shipping-cost-analysis/
├── data/
│   ├── raw/
│   │   ├── raw_sales.csv            messy sales extract (input)
│   │   └── raw_courier_costs.csv    messy courier extract (input)
│   └── clean/
│       ├── clean_orders.csv         cleaned, joined dataset (output)
│       └── cleaning_log.csv         every fault found and how it was handled (output)
├── src/
│   ├── generate_raw_data.py         creates the synthetic raw data, with faults built in
│   └── clean_data.py                cleans both extracts and joins them
├── notebooks/
│   └── shipping_cost_analysis.ipynb inspection, analysis, pricing scenarios and findings
├── tests/
│   └── test_pipeline.py             checks cleaning recovers the correct values
├── docs/
│   └── portfolio_summary.md         short write-up of the project
└── requirements.txt
```

## How to Run It

```bash
pip install -r requirements.txt

python src/generate_raw_data.py     # creates data/raw/*.csv
python src/clean_data.py            # creates data/clean/*.csv
python -m pytest                    # runs the tests
jupyter notebook notebooks/shipping_cost_analysis.ipynb
```

The raw data is already included, so you can go straight to the notebook. The generator uses a fixed random seed, so re-running it gives identical files.

## The Data

Two raw extracts, as if exported from two different systems and linked by order number.

**`raw_sales.csv`** (20,080 rows)

| Column | Meaning |
|---|---|
| `order_id` | Order number, used to join the two files |
| `order_date` | Date of the order |
| `customer_type` | One of five customer types |
| `order_value` | Value of the goods ordered (£) |
| `customer_postage_charge` | Postage the customer paid (£) |

**`raw_courier_costs.csv`** (19,988 rows)

| Column | Meaning |
|---|---|
| `order_id` | Order number |
| `ship_date` | Date the parcel was shipped |
| `courier` | One of three couriers |
| `courier_postage_charge` | What the courier charged (£) |

## Data Cleaning

The raw files contain the kinds of faults real exports have. `src/clean_data.py` handles each one, and logs how many rows it touched in `data/clean/cleaning_log.csv`.

| Fault | How it is handled |
|---|---|
| Exact duplicate rows | Removed |
| Inconsistent labels (`online shop`, ` Trade `, `courier  a`) | Standardised to the five customer types and three couriers |
| Order values stored as text (`£1,250.00`) | Converted to numbers |
| Mixed date formats (`2025-11-25` and `25/11/2025`) | Converted to real dates |
| Zero or negative order values | Removed |
| Blank customer types, postage charges or courier charges | Removed, because a missing value can't be reliably guessed (a blank charge could be free postage or a data fault) |
| Zero courier charges (labels never scanned) | Removed from the cost comparison, because no parcel moved at that price |
| Orders with no courier record, and courier rows with no matching order | Excluded, with the counts logged |

The script keeps about 97% of distinct sales orders. It stops with an error, instead of passing data through quietly, if it meets a label it doesn't recognise or if any order appears twice after the join.

## Testing

`tests/test_pipeline.py` generates messy data, cleans it, and compares the result with the known correct values. It checks that:

- the raw data really is messy
- the cleaned data has no duplicates or blanks
- every cleaned value matches the original, and no orders were invented
- an unrecognised label raises an error

## Limitations

- **The data is synthetic**, so the patterns are built in. The value of the project is the method.
- **Price sensitivity is assumed, not measured.** The 90% and 80% order-retention cases in the pricing model are what-ifs.
- **Parcel weight isn't in the dataset**, so the notebook can't test why one courier costs more. Adding it is the obvious next step.
- **Averages hide variation.** A flat rate loses more on heavy parcels than on light ones.
- **Affordability matters as well as margin.** The underpaying group is one of the smallest customer types, and small, volunteer-led organisations may have little room in their budgets.

## Tools

Python (pandas, NumPy, matplotlib), Jupyter, pytest.
