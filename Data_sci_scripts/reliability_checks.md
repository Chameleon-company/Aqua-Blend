# Reliability checks: results and limitations

**Author:** Mukesh Epuri (Reliability)
**Data checked:** CSV export of `Final_Data`, 9 December 2026 (32,339 rows, 46 monitoring locations)
**Code checked:** the data-quality report (`Data_sci_scripts/data_quality_report/`) and the WMIS ETL pipeline merged in PR #65

This document records which reliability checks exist for the water-quality data, what they found, and what they do not cover. The rules behind the checks are in the data-wrangling conventions (`Data_sci_scripts/Documentation.md`).

---

## 1. Checks

### 1.1 Data checks (data-quality report)

The script `data_quality_report.py` reads a CSV export of `Final_Data` and applies these checks. It only reads the file; nothing in the database is changed.

| Check | What it catches | Conventions section |
|---|---|---|
| Missing values per column | blank cells in each column | 2 |
| `all_zero_reading` | pH, temperature and turbidity all 0 on the same row (likely missing readings stored as zeros) | 5 |
| `suspect_zero` | a single 0 on a row with real values elsewhere | 5 |
| `extreme_value` | turbidity above 500 | 5 |
| Out-of-range values | pH outside 4.0–10.5, alkalinity outside 5–200, temperature outside 0.1–40 | 5 |
| Sampling frequency | whether each station has daily or irregular readings | 6 |
| Missing dates | expected dates with no row (daily stations only) | 6 |
| Suspect dates | dates with a row whose readings all carry a zero flag | 6 |
| `data_ended` | a station's valid readings stop more than 30 days before the end of the data | 6 |
| `low_coverage` | missing plus suspect dates above 20% of expected dates | 6 |
| `constant_value` | the same alkalinity value at every row of a station (likely a placeholder) | 2 |
| `duplicate_timestamp` | the same station and moment twice, after timestamps are normalised to UTC | 4 |

### 1.2 Automated tests

`test_data_quality_report.py` has 4 tests for timestamp normalisation and duplicate detection. All 4 pass.

| Test | Checks that |
|---|---|
| same moment in different formats | `2024-01-01 00:00:00`, `2024-01-01T00:00:00Z` and `2024-01-01T11:00:00+11:00` are one moment |
| duplicates across formats | two rows for the same station and moment are flagged, even in different formats |
| same time, another station | the same time at a different station is not a duplicate |
| unreadable timestamp | an unreadable timestamp is not flagged as a duplicate |

The script was also checked against a synthetic file built to match the known findings (32,339 rows, 44 daily stations, 2 reservoirs, 663 all-zero rows). It reproduced every count, and it caught removed rows, a duplicate and an unreadable timestamp that were added on purpose.

### 1.3 ETL pipeline checks

The cleaning script (`clean_wmis_batch1_standalone.py`) and the validation in the upload script (`supabase_final_data_upsert.py`) from PR #65 were checked by running the cleaner on a small test file of raw WMIS rows and running the upload validation rules on its output. The full Airflow run and the upload to Supabase were not run.

---

## 2. Results

### 2.1 Data (`Final_Data`)

| Result | Value |
|---|---|
| Rows / monitoring locations | 32,339 / 46 (44 daily, 2 irregular reservoirs) |
| Missing dates at daily stations | 0 |
| All-zero rows (`all_zero_reading`) | 663: Lake Lookout @ Bael Bael 348, Avoca River @ Quambatook 315 |
| Valid coverage at those two stations | 52.4% and 56.9%, although both have a row for every day |
| Stations flagged `data_ended` and `low_coverage` | 2 (the same two stations) |
| Lone zeros (`suspect_zero`) | 1 (Thomson Reservoir, pH 0 on 1992-04-22) |
| Turbidity above 500 (`extreme_value`) | 111, kept and counted as valid coverage |
| Duplicates | 0 |
| Missing values | temperature about 12%, alkalinity about 90%, colour 100% |
| Constant alkalinity | 3 locations (Thomson, O'Shannassy, Barwon River @ Geelong), the same 3 that hold all cost and capacity values, so these values were likely entered by hand |

The out-of-range counts (pH 664, temperature 663) are almost entirely the all-zero rows; there are no other out-of-range values.

**Main finding:** a row count makes the two zero-filled stations look complete. Counting suspect dates separately shows that about half of their 2023–2024 data is not real.

### 2.2 ETL pipeline (PR #65)

Four issues were found and confirmed on the merged code. They were reported on PR #65 with tested fixes and are **not yet fixed**.

| # | Issue | Effect |
|---|---|---|
| 1 | `M/D/YYYY` dates get 1900 added to the year (`1/2/2024` becomes `3924/01/02`) | A wrong date passes validation and would be uploaded |
| 2 | Non-numeric values such as `<0.5` are turned into blanks with no warning | Below-detection-limit results are lost silently |
| 3 | WMIS `quality_code` is downloaded but dropped | The evidence that explains zero readings (for example code 161) is lost |
| 4 | Rows with pH, turbidity and temperature all 0 pass validation | The zero-fill problem can be loaded again |

One question was also raised: the cleaner labels reservoirs `Surface Water (Reservoir)`, while existing `Final_Data` rows use `Surface Water (On-stream Reservoir)`.

---

## 3. Limitations

- **One snapshot.** The results come from one CSV export (9 December 2026). New data has to be exported and the report run again; nothing runs automatically yet.
- **Frequency is inferred.** One row per day in the export does not prove the original measurements were taken daily.
- **The cause of the zeros is not confirmed.** They are flagged, not interpreted. Confirming them needs the original WMIS records or quality codes.
- **Timezone is assumed.** Timestamps without a timezone are treated as UTC until the source timezone is confirmed.
- **Thresholds are proposals.** The plausible ranges, the 20% `low_coverage` limit and the 30-day `data_ended` limit still need team and Product Owner agreement.
- **Test coverage is partial.** The automated tests cover timestamp normalisation and duplicates only. The other checks were verified against the synthetic file and the real data, not by automated tests.
- **The ETL was checked in parts.** The cleaner and the upload validation were tested on a small file; the full Airflow run and the Supabase upload were not.
- **Flags are not stored in the database.** They exist only in the report output (`output/flagged_rows.csv`). The proposed `data_quality_flags` and `duplicate_readings` tables are not built yet.

---

## 4. Next steps

1. Fix the four ETL issues in a follow-up PR with the ETL owner.
2. Agree the thresholds and the proposed tables, then finalise the conventions to v1.0.
3. Add the data checks to the Airflow pipeline so they run on every load.
4. Add automated tests for the remaining checks.

## 5. Re-running the checks

From the repository root, with a CSV export of `Final_Data` (not committed):

```
pip install pandas pytest
python Data_sci_scripts/data_quality_report/data_quality_report.py --input Final_Data.csv
python -m pytest Data_sci_scripts/data_quality_report -q
```
