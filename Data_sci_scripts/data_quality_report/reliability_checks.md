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

[`test_data_quality_report.py`](test_data_quality_report.py) has 4 tests for timestamp normalisation and duplicate detection. All 4 pass on master (21 December 2026, `python -m pytest Data_sci_scripts/data_quality_report -v`: `4 passed`).

| Test | Checks that |
|---|---|
| same moment in different formats | `2024-01-01 00:00:00`, `2024-01-01T00:00:00Z` and `2024-01-01T11:00:00+11:00` are one moment |
| duplicates across formats | two rows for the same station and moment are flagged, even in different formats |
| same time, another station | the same time at a different station is not a duplicate |
| unreadable timestamp | an unreadable timestamp is not flagged as a duplicate |

The script was also checked against a synthetic file built to match the known findings (32,339 rows, 44 daily stations, 2 reservoirs, 663 all-zero rows). It reproduced every count, and it caught removed rows, a duplicate and an unreadable timestamp that were added on purpose.

### 1.3 ETL pipeline checks

The cleaning script (`clean_wmis_batch1_standalone.py`) and the validation in the upload script (`supabase_final_data_upsert.py`) from PR #65 were checked by running the cleaner on a small test file of raw WMIS rows and running the upload validation rules on its output. The test file and the command are in the appendix, so the results can be reproduced. The full Airflow run and the upload to Supabase were not run.

---

## 2. Results

### 2.1 Data (`Final_Data`)

Source: [`data_quality_report.md`](data_quality_report.md) and the CSV files in [`output/`](output/), produced by the data-quality report (merged in PR #67).

| Result | Value |
|---|---|
| Rows / monitoring locations | 32,339 / 46 (44 daily, 2 irregular reservoirs) |
| Missing dates at daily stations | 0 |
| All-zero rows (`all_zero_reading`) | 663 rows where pH, temperature and turbidity are all 0: Lake Lookout @ Bael Bael 348, Avoca River @ Quambatook 315 |
| Valid coverage at those two stations | 52.4% and 56.9%, although both have a row for every day |
| Stations flagged `data_ended` and `low_coverage` | 2 (the same two stations) |
| Lone zeros (`suspect_zero`) | 1 row where only pH is 0 (Thomson Reservoir, 1992-04-22; its other values are real) |
| Turbidity above 500 (`extreme_value`) | 111, kept and counted as valid coverage (see the note below) |
| Duplicates | 0 |
| Missing values | temperature about 12%, alkalinity about 90%, colour 100% |
| Constant alkalinity | 3 locations (Thomson, O'Shannassy, Barwon River @ Geelong), the same 3 that hold all cost and capacity values, so these values were likely entered by hand |

**How the zero counts fit together:**

| Count | Made up of |
|---|---|
| 664 rows with pH = 0 | 663 all-zero rows + 1 lone pH 0 at Thomson |
| 663 rows with temperature = 0 | the 663 all-zero rows only |
| 663 rows with turbidity = 0 | the 663 all-zero rows only |
| 664 suspect dates | 348 at Lake Lookout + 315 at Avoca (daily stations, one row per date) + 1 at Thomson. Thomson is an irregular station, so its suspect date is reported separately and is not part of the daily coverage percentages |

So the out-of-range counts in the report (pH 664, temperature 663) are these same zero rows. There are no other out-of-range values.

**Why extreme turbidity still counts towards coverage:** coverage measures whether a real reading exists for a date. An all-zero row means nothing valid was recorded, so that date is suspect. A turbidity reading above 500 NTU is still a reading, and very high turbidity is physically possible during floods and high river flows. So these 111 rows are kept and flagged `extreme_value` for review, but they still count as covered dates. Removing them would understate coverage and could hide real high-flow events that the MILP needs to see. If a reviewer later confirms a value is a sensor error, its flag can be changed so the date becomes suspect. This rule follows the data-wrangling conventions (section 5: flag, never delete).

**Main finding:** a row count makes the two zero-filled stations look complete. Counting suspect dates separately shows that about half of their 2023–2024 data is not real.

### 2.2 ETL pipeline (PR #65)

Four issues were found and confirmed on the merged code. They were reported in a comment on [PR #65](https://github.com/Chameleon-company/Aqua-Blend/pull/65) with tested fixes and are **not yet fixed**. Code links point to the exact lines on master.

| # | Issue | Code | Test input | Observed result |
|---|---|---|---|---|
| 1 | `M/D/YYYY` dates get 1900 added to the year | [cleaner, line 100](https://github.com/Chameleon-company/Aqua-Blend/blob/0f701e908cf987b64c005d73ace1763bf1acedd1/Data_sci_scripts/clean_wmis_batch1_standalone.py#L100) | `1/2/2024` | `3924/01/02`, which pandas 3 accepts as a valid date, so it passes validation and would be uploaded |
| 2 | Non-numeric values are turned into blanks with no warning | [cleaner, line 164](https://github.com/Chameleon-company/Aqua-Blend/blob/0f701e908cf987b64c005d73ace1763bf1acedd1/Data_sci_scripts/clean_wmis_batch1_standalone.py#L164) | turbidity `<0.5` | blank turbidity, no warning |
| 3 | WMIS `quality_code` is downloaded but dropped | [cleaner, line 177](https://github.com/Chameleon-company/Aqua-Blend/blob/0f701e908cf987b64c005d73ace1763bf1acedd1/Data_sci_scripts/clean_wmis_batch1_standalone.py#L177) | rows with `quality_code` 161 | no `quality_code` column in the cleaned output |
| 4 | Rows with pH, turbidity and temperature all 0 pass validation | [upload script, lines 219–220](https://github.com/Chameleon-company/Aqua-Blend/blob/0f701e908cf987b64c005d73ace1763bf1acedd1/Data_sci_scripts/supabase_final_data_upsert.py#L219-L220) | pH 0, turbidity 0, temperature 0 | passes the pH 0–14 check; no warning |

One question was also raised: the cleaner labels reservoirs `Surface Water (Reservoir)` ([line 70](https://github.com/Chameleon-company/Aqua-Blend/blob/0f701e908cf987b64c005d73ace1763bf1acedd1/Data_sci_scripts/clean_wmis_batch1_standalone.py#L70)), while existing `Final_Data` rows use `Surface Water (On-stream Reservoir)`.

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

---

## Appendix: reproducing the ETL results

Save this as `raw.csv` (six raw WMIS rows, made up for testing):

```csv
station,station_name,parameter,variable_code,datasource,matched_variable_name,datetime,value,quality_code
415224,LAKE LOOKOUT @ BAEL BAEL,pH,810.00,WQ,pH,2024-03-01 00:00:00,0,161
415224,LAKE LOOKOUT @ BAEL BAEL,Turbidity,811.00,WQ,Turbidity,2024-03-01 00:00:00,0,161
415224,LAKE LOOKOUT @ BAEL BAEL,Water Temperature,450.00,WQ,Water Temperature,2024-03-01 00:00:00,0,161
225103,THOMSON RESERVOIR,pH,810.00,WQ,pH,2024-03-01 00:00:00,7.2,1
225103,THOMSON RESERVOIR,Turbidity,811.00,WQ,Turbidity,2024-03-01 00:00:00,<0.5,1
226000,MORWELL R @ YALLOURN,pH,810.00,WQ,pH,1/2/2024,7.0,1
```

Then run the cleaner from the repository root:

```
python Data_sci_scripts/clean_wmis_batch1_standalone.py raw.csv --out cleaned.csv
```

In `cleaned.csv`: the Morwell row's date is `3924/01/02` (issue 1), Thomson's turbidity is blank (issue 2), there is no `quality_code` column (issue 3), and the Lake Lookout row has pH, turbidity and temperature all 0 (issue 4: it passes the upload script's pH 0–14 check).
