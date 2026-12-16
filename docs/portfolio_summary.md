# Are We Charging the Right Amount for Postage?

*A Python analysis of postage charged against courier cost, across five customer types. Built on synthetic data.*

## Overview

I wanted to find out whether the postage we charge customers covers what the couriers charge us, and if not, which customers are underpaying and what it would take to put that right. The original analysis was completed on real data. I have rebuilt it in Python, using synthetic data that follows the same structure, so that I can share the method publicly without sharing anything commercially sensitive.

## The Data and How I Cleaned It

The project starts from two raw extracts, as if exported from two different systems and linked only by order number: 20,080 sales rows and 19,988 courier rows. Both were deliberately messy, with duplicate rows, blanks, inconsistent labels (such as "online shop" and " Online Shop"), mixed date formats, prices stored as text with a £ symbol, and orders that appear in one extract but not the other.

I wrote the cleaning as a standalone script rather than as a series of notebook cells, so that every rule is logged, can be re-run, and is covered by tests that check the cleaned data against the known correct values. Where a value couldn't be recovered (a blank postage charge could be free postage or a data fault, for example) I removed the row instead of guessing. After cleaning, 97.2% of distinct orders were kept, and the log records how many rows each rule touched.

## What I Found

- Postage brings in around £16,900 more than the couriers charge across 19,447 orders, so the picture overall looks healthy.
- Independent Shop is the only customer type losing money, at £2.38 per order (£1,894 across the year). Every other type pays more than the courier charges, on average, with Online Shop earning most of the surplus simply because it has the most orders.
- Break-even for Independent Shop would be a flat rate of about £5.95, a 70% rise on the current £3.50.
- Courier B costs £2.37 more per order than customers pay for it. Parcel weight isn't in the data, so I can't confirm why, although heavier parcels seem a likely cause.

## Recommendations

- Leave the other customer types' postage prices unchanged, as they already cover their costs.
- Raise the Independent Shop rate in steps rather than in one jump. A 70% increase is large, and it could be worth reviewing after a quarter using real order volumes (the notebook models 100%, 90% and 80% of orders being kept, but these are assumptions rather than forecasts).
- Add parcel weight to the data and test a weight-based charge, starting with Courier B.

## Results and Reflections

I was pleased with how much clearer the cleaning became once it lived in a script with a log and tests, because it is much easier to explain and challenge than a long run of notebook cells. If I did it again, I would build the tests first, and I would include parcel weight in the data from the start, as it is the biggest gap in the analysis.

The main limitation is that the data is synthetic, so the numbers show the method rather than a real result. I also tried to consider who bears the cost of any change: the group losing money is one of the smallest customer types, and small, volunteer-led organisations may have little room in their budgets, so affordability matters as much as margin.

## Tools

Python (pandas, NumPy, matplotlib), Jupyter, pytest.

**Code and notebook:** [add link to repository]
