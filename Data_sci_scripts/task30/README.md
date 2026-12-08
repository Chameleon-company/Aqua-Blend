# Task 30: Missing-data, date-gap and sampling-frequency report

**Author:** Mukesh Epuri (Data Quality)
**Applies:** Task 29 data-wrangling conventions, Draft v0.4 (`Data_sci_scripts/Documentation.md`)

`task30_report.py` reads a CSV export of `Final_Data` and writes a report on missing values, quality flags, sampling frequency and date gaps. It only reads the file: nothing in the database is changed.

## What it checks

| Check | Rule (Task 29 section) |
|---|---|
| Missing values per column | A blank cell is missing. A recorded 0 counts as filled and is reported as a flag instead (2) |
| `all_zero_reading` | `ph`, `temperature` and `turbidity` all 0 on the same row; raw values kept (5) |
| `suspect_zero` | a single 0 on a row with real values elsewhere (5) |
| `extreme_value` | turbidity above 500 (5) |
| Out-of-range values | pH 4.0–10.5, alkalinity 5–200, temperature 0.1–40 (5) |
| Sampling frequency | a station is **daily** if at least 90% of steps between recorded dates are one day, otherwise **irregular** (6) |
| Missing dates | expected dates with no row, daily stations only (6) |
| Suspect dates | dates with a row whose readings are all flagged (6) |
| `data_ended` | a daily station's valid readings stop more than 30 days before the end of the window (6) |
| `low_coverage` | missing + suspect dates above 20% of expected dates; threshold still to be agreed (6) |
| `constant_value` | every non-empty alkalinity value at a station is the same (2) |
| Duplicates | repeated `source_id` + `measurement_datetime` (4) |

Daily and irregular stations are never mixed in the same gap check. For irregular stations the report gives the median and longest interval between readings instead.

## Running it

1. Export `Final_Data` as CSV from Supabase (Table Editor → `Final_Data` → Export → CSV). Do not commit the export.
2. From the repository root:

```
pip install pandas
python Data_sci_scripts/task30/task30_report.py --input Final_Data.csv --out Data_sci_scripts/task30/output
```

## Output

| File | Contents |
|---|---|
| `task30_report.md` | the report |
| `station_summary.csv` | one row per monitoring location |
| `gap_runs.csv` | every run of missing or suspect dates (start, end, length) |
| `flagged_rows.csv` | `record_id` and flags for every flagged row |

## Testing

The script was checked on a synthetic file built to match the Task 27 and Task 29 findings: 32,339 rows, 44 stations with 731 daily rows, Thomson and O'Shannassy reservoirs, 663 all-zero rows (348 at Lake Lookout @ Bael Bael, 315 at Avoca River @ Quambatook) and one lone pH 0 at Thomson. The report reproduced those counts. Removed rows, a duplicate and an unparseable timestamp were also detected correctly.

It was then run on a CSV export of the real `Final_Data` table (9 December 2026). The results in `output/` match the Task 27 and Task 29 figures: 32,339 rows, 0 missing dates, 663 all-zero rows (348 at Lake Lookout, 315 at Avoca), 111 turbidity values above 500 and 0 duplicates.

## Limitations

- Frequency is inferred from the export. Daily coverage does not prove the original measurements were taken daily.
- Zeros are flagged, not interpreted. Whether they mean "no valid reading" needs the original records or WMIS quality codes.
- The plausible ranges, the 20% `low_coverage` threshold and the 30-day `data_ended` limit are proposals that need team agreement.
