# Data-quality report: missing data, date gaps and sampling frequency

**Source:** `Final_Data.csv` (CSV export of `Final_Data`, read only)
**Conventions applied:** data-wrangling conventions, Draft v0.4
**Rows:** 32,339 · **Monitoring locations:** 46 · **Stations with daily records:** 44 · **Irregular stations:** 2

## 1. Summary

- 44 stations have daily records over 2023-01-01 to 2024-12-31. 44 of them have no missing dates.
- 663 rows have pH, temperature and turbidity all 0 (`all_zero_reading`). They keep their raw values and are counted as suspect dates, not as coverage.
- 2 daily station(s) stop having valid readings more than 30 days before the end of the window (`data_ended`).
- 2 daily station(s) are missing or suspect on more than 20% of expected dates (`low_coverage`, threshold still to be agreed).
- Duplicate `source_id` + `measurement_datetime` rows: 0, compared after normalising timestamps to UTC, so the same moment written in different formats is caught. Unparseable timestamps: 0. Timestamps with an explicit timezone: 0; timestamps without one are treated as UTC until the source timezone is confirmed.

## 2. Missing values by column

A recorded 0 counts as filled here; zeros are reported separately in section 3.

| column | filled | missing | missing_pct |
|---|---|---|---|
| ph | 32339 | 0 | 0.0 |
| turbidity | 32339 | 0 | 0.0 |
| temperature | 28509 | 3830 | 11.8 |
| alkalinity | 3099 | 29240 | 90.4 |
| colour | 0 | 32339 | 100.0 |
| capacity_ml | 906 | 31433 | 97.2 |
| cost_per_ml | 906 | 31433 | 97.2 |
| measurement_datetime | 32339 | 0 | 0.0 |

## 3. Quality flags (conventions, sections 5 and 7)

| flag | rows |
|---|---|
| all_zero_reading | 663 |
| suspect_zero | 1 |
| extreme_value | 111 |
| ph_out_of_range | 664 |
| alkalinity_out_of_range | 0 |
| temperature_out_of_range | 663 |
| duplicate_timestamp | 0 |

Rows by station with `all_zero_reading`:

| source_id | source_name | all_zero_rows |
|---|---|---|
| 408203 | AVOCA RIVER @ QUAMBATOOK | 315 |
| 408603 | LAKE LOOKOUT @ BAEL BAEL | 348 |

## 4. Sampling frequency

Frequency is inferred from the data: a station is **daily** if at least 90% of the steps between its recorded dates are one day; otherwise it is **irregular**. Daily coverage in the export does not prove the original measurements were taken daily (conventions, section 8, question 3).

- 32,164 of 32,339 rows are timestamped `00:00:00`.

### 4.1 Irregular stations

These are not included in the daily gap check.

| source_id | source_name | rows | first_date | last_date | median_interval_days | max_interval_days | longest_gap | suspect_dates |
|---|---|---|---|---|---|---|---|---|
| 225103 | Thomson Reservoir | 46 | 1991-02-14 | 1994-11-02 | 29 | 57 | 1991-10-03 to 1991-11-29 | 1 |
| 229421 | O'Shannassy Reservoir | 129 | 2007-06-06 | 2025-12-19 | 35 | 1124 | 2018-06-01 to 2021-06-29 | 0 |

## 5. Date gaps at stations with daily records

**Missing dates** have no row. **Suspect dates** have a row, but every reading on that date is flagged (`all_zero_reading` or `suspect_zero`). Only these two zero flags make a date suspect: a date flagged only for high turbidity (`extreme_value`) or an out-of-range value still counts towards coverage, because a high reading may be a real event such as a flood. Expected dates run from each station's first date to the end of the daily window (2024-12-31).

### 5.1 Stations with missing or suspect dates

| source_id | source_name | first_date | last_valid_date | expected_dates | missing_dates | suspect_dates | coverage_pct | low_coverage | data_ended |
|---|---|---|---|---|---|---|---|---|---|
| 408203 | AVOCA RIVER @ QUAMBATOOK | 2023-01-01 | 2024-02-20 | 731 | 0 | 315 | 56.9 | True | True |
| 408603 | LAKE LOOKOUT @ BAEL BAEL | 2023-01-01 | 2024-01-18 | 731 | 0 | 348 | 52.4 | True | True |

Stations with daily records and no missing or suspect dates: 42.

### 5.2 Longest runs

| source_id | source_name | kind | start | end | days |
|---|---|---|---|---|---|
| 408603 | LAKE LOOKOUT @ BAEL BAEL | suspect | 2024-01-19 | 2024-12-31 | 348 |
| 408203 | AVOCA RIVER @ QUAMBATOOK | suspect | 2024-02-21 | 2024-12-31 | 315 |

The full list is in `gap_runs.csv`.

## 6. Placeholder values

Stations where every non-empty `alkalinity` value is the same (`constant_value`): 3.

| source_id | source_name |
|---|---|
| 225103 | Thomson Reservoir |
| 229421 | O'Shannassy Reservoir |
| 233217 | BARWON RIVER @ GEELONG |

## 7. Output files

- `output/station_summary.csv`: one row per monitoring location
- `output/gap_runs.csv`: every run of missing or suspect dates
- `output/flagged_rows.csv`: `record_id` and flags for every flagged row
