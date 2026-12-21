# Data-quality report: missing data, date gaps and sampling frequency

**Author:** Mukesh Epuri (Data Quality)
**Applies:** the data-wrangling conventions, Draft v0.4 (`Data_sci_scripts/Documentation.md`)

`data_quality_report.py` reads a CSV export of `Final_Data` and writes a report on missing values, quality flags, sampling frequency and date gaps. It only reads the file: nothing in the database is changed.

**Latest report: [data_quality_report.md](data_quality_report.md)** (run on the real `Final_Data` export, 9 December 2026).

## Folder layout

```
data_quality_report/
├── README.md               this file
├── data_quality_report.py        the script
├── test_data_quality_report.py   automated tests
├── data_quality_report.md        the report
└── output/
    ├── station_summary.csv
    ├── gap_runs.csv
    └── flagged_rows.csv
```

## What it checks

| Check | Rule (conventions section) |
|---|---|
| Missing values per column | A blank cell is missing. A recorded 0 counts as filled and is reported as a flag instead (2) |
| `all_zero_reading` | `ph`, `temperature` and `turbidity` all 0 on the same row; raw values kept (5) |
| `suspect_zero` | a single 0 on a row with real values elsewhere (5) |
| `extreme_value` | turbidity above 500 (5) |
| Out-of-range values | pH 4.0–10.5, alkalinity 5–200, temperature 0.1–40 (5) |
| Sampling frequency | a station is **daily** if at least 90% of steps between recorded dates are one day, otherwise **irregular** (6) |
| Missing dates | expected dates with no row, daily stations only (6) |
| Suspect dates | dates with a row whose readings all carry a zero flag (`all_zero_reading` or `suspect_zero`). A date flagged only for high turbidity or an out-of-range value still counts towards coverage (6) |
| `data_ended` | a daily station's valid readings stop more than 30 days before the end of the window (6) |
| `low_coverage` | missing + suspect dates above 20% of expected dates; threshold still to be agreed (6) |
| `constant_value` | every non-empty alkalinity value at a station is the same (2) |
| Duplicates (`duplicate_timestamp`) | repeated `source_id` + `measurement_datetime`, compared after normalising timestamps (4) |

**Timestamps:** before any comparison, every `measurement_datetime` is converted to one form. ISO 8601 text with or without a timezone is accepted, so `2024-01-01 00:00:00`, `2024-01-01T00:00:00Z` and `2024-01-01T11:00:00+11:00` are the same moment and are caught as duplicates. Values with a timezone are converted to UTC; values without one are treated as UTC until the source timezone is confirmed (conventions, section 8, question 4). The report counts how many timestamps carried a timezone.

Daily and irregular stations are never mixed in the same gap check. For irregular stations the report gives the median and longest interval between readings instead.

## Running it

1. Export `Final_Data` as CSV from Supabase (Table Editor → `Final_Data` → Export → CSV). Do not commit the export.
2. From the repository root:

```
pip install pandas
python Data_sci_scripts/data_quality_report/data_quality_report.py --input Final_Data.csv
```

This writes `data_quality_report.md` into `Data_sci_scripts/data_quality_report/` and the three CSV files into `Data_sci_scripts/data_quality_report/output/`, matching the layout above. To write the same layout somewhere else, add `--out <folder>`.

## Output

| File | Contents |
|---|---|
| [`data_quality_report.md`](data_quality_report.md) | the report |
| [`output/station_summary.csv`](output/station_summary.csv) | one row per monitoring location |
| [`output/gap_runs.csv`](output/gap_runs.csv) | every run of missing or suspect dates (start, end, length) |
| [`output/flagged_rows.csv`](output/flagged_rows.csv) | `record_id` and flags for every flagged row |

## Testing

Automated tests (timestamp normalisation and duplicate detection):

```
pip install pandas pytest
python -m pytest Data_sci_scripts/data_quality_report -q
```

The script was checked on a synthetic file built to match the findings of Jahan's database review and the conventions: 32,339 rows, 44 stations with 731 daily rows, Thomson and O'Shannassy reservoirs, 663 all-zero rows (348 at Lake Lookout @ Bael Bael, 315 at Avoca River @ Quambatook) and one lone pH 0 at Thomson. The report reproduced those counts. Removed rows, a duplicate and an unparseable timestamp were also detected correctly.

It was then run on a CSV export of the real `Final_Data` table (9 December 2026). The results in `data_quality_report.md` and `output/` match the figures in Jahan's database review and the conventions: 32,339 rows, 0 missing dates, 663 all-zero rows (348 at Lake Lookout, 315 at Avoca), 111 turbidity values above 500 and 0 duplicates.

## Limitations

- Frequency is inferred from the export. Daily coverage does not prove the original measurements were taken daily.
- Zeros are flagged, not interpreted. Whether they mean "no valid reading" needs the original records or WMIS quality codes.
- The plausible ranges, the 20% `low_coverage` threshold and the 30-day `data_ended` limit are proposals that need team agreement.
