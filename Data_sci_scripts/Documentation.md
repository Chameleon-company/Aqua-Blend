# Data-Wrangling Conventions (DRAFT v0.4)

**Team:** Data Engineering (`Data_sci_scripts/`)
**Author:** Mukesh Epuri (Data Quality)
**Status:** Draft v0.4, updated after the third PR review. To be finalised together with the data-quality report (missing data, date gaps and sampling frequency) in `Data_sci_scripts/data_quality_report/`.
**Related work:** Jahan's PR (same data findings) and Asma's ETL pipeline PR. This document is meant to be applied by that ETL.
**Scope:** Rules for cleaning and standardising water-quality data before it is loaded into `Final_Data`, the agreed ETL target.

> Evidence in this document comes from read-only queries on the `Final_Data` table (32,339 rows, 46 monitoring locations). Nothing in the production database was changed.

> **Current vs proposed.** This document sets the conventions the ETL should apply. Where it describes how `Final_Data` is today, it says **Current**. Everything marked **Proposed** is not implemented yet. The current `Final_Data` schema is described in the PR #62 data dictionary (`Data_sci_scripts/docs/schema/`): it has no quality-flag, original-value or duplicate-review columns or tables.

---

## 1. Naming, data types, units and dates

| Rule | Convention (target for the ETL) |
|---|---|
| Column names | lowercase snake_case, no spaces or special characters |
| Identifiers | `source_id` and `source_name` are stored as text exactly as issued, trimmed of whitespace, never converted to numbers |
| Numeric values | stored as numeric types, never text; decimal point is `.` |
| Dates and times | **Proposed:** the ETL converts `measurement_datetime` to a real timestamp in ISO 8601 (`YYYY-MM-DD HH:MM:SS`). **Current:** `Final_Data` stores it as text (see the finding below) |
| Units | each parameter has one standard unit, recorded in the table below; source values in other units are converted at load time and the conversion is documented |

**Finding (current):** `measurement_datetime` is stored as **text** in `Final_Data`, not as a timestamp (PR #62 data dictionary). The ETL should convert it. Timezone handling is still an open question (see section 8).

**`Final_Data` columns checked:** `record_id`, `source_id`, `source_name`, `source_type`, `capacity_ml`, `measurement_datetime`, `cost_per_ml`, `ph`, `alkalinity`, `turbidity`, `created_at`, `colour`, `temperature`.

**Units used in `Final_Data`** (confirmed in PR review; to be checked against Jahan's PR):

| Parameter | Unit |
|---|---|
| `ph` | pH units |
| `turbidity` | NTU |
| `alkalinity` | mg/L as CaCO3 |
| `temperature` | degrees C |
| `capacity_ml` | megalitres |
| `cost_per_ml` | cost per megalitre |

---

## 2. Missing values

- Missing means **NULL**. Never use 0, -1 or text such as "N/A" for a missing value.
- `ph`, `turbidity` and `measurement_datetime` are core fields and are filled in every current row. A new row missing a core field is flagged for review, not silently loaded.
- Do not impute (fill in) values unless the team approves a written method.
- Sparse columns stay sparse. They are not filled to look complete.
- A value of 0 is not accepted as a stand-in for missing. A pH of 0 is physically unreasonable, and turbidity shows the opposite problem (very large values, up to 983.3), which may be sensor misreadings. Both are flagged (section 5) and never changed silently.

**Evidence (32,339 rows):**

| Column | Filled | Missing |
|---|---|---|
| `ph` | 32,339 | 0 |
| `turbidity` | 32,339 | 0 |
| `measurement_datetime` | 32,339 | 0 |
| `temperature` | 28,509 | about 12% |
| `alkalinity` | 3,099 | about 90% |
| `colour` | 0 | 100% |

**Placeholder values:** a column that holds the same single value for every row of a station is treated as a placeholder, not a measurement, and is flagged `constant_value`. In the data I checked, `alkalinity` varies only at a few river stations (for example Loddon River at Kerang, Loddon River at Serpentine Weir and Murray River at Swan Hill). A reviewer pointed out that the values differ between rivers because they were recorded at monitoring stations along those rivers (see Jahan's PR). Other stations, including both reservoirs, show one fixed value. These are flagged `constant_value` so they are not mistaken for repeated measurements.

---

## 3. Below-detection-limit results

Every value in the current table is already numeric, so this does not apply yet. For future sources:
- Keep the original text (for example `<0.5`) in a separate column.
- Store the detection limit as a number.
- Add the flag `below_detection_limit`.
- Do not replace the value with 0 or with half the limit without team approval.

---

## 4. Duplicates

**Current:** `Final_Data` has a unique constraint on (`source_id`, `measurement_datetime`), and the table has 0 duplicates under this rule. Because `measurement_datetime` is stored as text, this constraint compares the text exactly: the same moment written in two formats (for example `2024-01-01 00:00:00` and `2024-01-01T00:00:00Z`) would not be caught. All current values use the same format and carry no timezone, so this has not happened yet.

**Proposed** (to be agreed with the ETL owner and implemented in a follow-up PR; the current ETL does not write to `duplicate_readings`):

- A reading is uniquely identified by `source_id` + `measurement_datetime`.
- **Timestamps are normalised before they are compared.** The ETL converts every `measurement_datetime` to one standard form first: ISO 8601 text with or without a timezone is accepted, values with a timezone are converted to UTC, and values without one are treated as UTC until the source timezone is confirmed (section 8, question 4). So `2024-01-01 00:00:00`, `2024-01-01T00:00:00Z` and `2024-01-01T11:00:00+11:00` count as the same moment.
- If the ETL meets a second row with the same key, it does not insert it into `Final_Data`. The first row loaded stays in `Final_Data`.
- If the second row's values are identical, the ETL only logs the duplicate.
- If the values differ (a **conflicting duplicate**), the ETL writes the complete second row to a separate review table, `duplicate_readings`, and flags the row kept in `Final_Data` as `conflicting_duplicate`. Each `duplicate_readings` row holds:
  - `source_id` and `measurement_datetime` (the shared key)
  - `kept_record_id`, the `record_id` of the row kept in `Final_Data`
  - every reading value of the second row, unchanged (`ph`, `alkalinity`, `turbidity`, `temperature`, `colour`, `capacity_ml`, `cost_per_ml`)
  - the load batch or source file it came from, and the time it was loaded (`loaded_at`)
  - `review_status` (`pending` until a reviewer decides) and `resolution` (which record was used, and why)
- A reviewer compares both records and decides which one to use. Neither record is deleted.
- **How a reviewer retrieves both readings:** the first reading is the row in `Final_Data`; the second is the matching row in `duplicate_readings`, linked by `kept_record_id`. One query shows them side by side:

  ```sql
  SELECT f.record_id, f.source_id, f.measurement_datetime,
         f.ph AS kept_ph, d.ph AS second_ph,
         f.turbidity AS kept_turbidity, d.turbidity AS second_turbidity,
         f.temperature AS kept_temperature, d.temperature AS second_temperature,
         d.loaded_at, d.review_status
  FROM "Final_Data" f
  JOIN duplicate_readings d ON d.kept_record_id = f.record_id
  WHERE d.review_status = 'pending';
  ```

  Rows flagged `conflicting_duplicate` in `data_quality_flags` (section 7) point to the same `record_id`, so a reviewer can start from either table. This query depends on the proposed tables and is not available until they are built.
- The table name, columns and handling are a proposed design only. They will be agreed with the ETL owner before being implemented in a follow-up PR.

---

## 5. Outliers, valid ranges and zeros

**Observed ranges:** pH 0.00 to 10.30; turbidity 0.000 to 983.300; alkalinity 10 to 108; temperature 0.0 to 33.6.

| Parameter | Plausible range (proposed) | Rule | Reference |
|---|---|---|---|
| `ph` | 4.0 to 10.5 | outside this range, flag | wide validation bounds. Guideline values are narrower: 6.5 to 8.5 (Australian Drinking Water Guidelines, aesthetic) and 6.5 to 8.0 (ANZECC 2000, upland rivers) |
| `turbidity` | 0 and above | above 500: flag `extreme_value`, keep the value | Drinking water guideline is below 5 NTU (ADWG, aesthetic). 500 is my own screening limit, based on the data (111 rows above it) |
| `alkalinity` | 5 to 200 | outside this range, flag | no health-based guideline. Range is my own, based on observed values (10 to 108) |
| `temperature` | 0.1 to 40 | outside this range, flag | physical bounds for liquid fresh water. Own proposal |

The plausible ranges are **data-validation bounds** to catch impossible or suspect values. They are not drinking-water limits. Where a guideline exists, it is listed so the team can decide whether to flag values outside it as well. Bounds without a published reference are my own proposals and need a check by the team, the mentor or the Product Owner.

**Zeros:**
- If `ph`, `temperature` and `turbidity` are **all 0** on the same row, keep the raw values and flag the row `all_zero_reading` for review. Do not convert them to NULL yet: the cause is not confirmed (section 8, question 2).
- Convert the values to NULL only when the original records or quality codes confirm that the zeros mean "no valid reading". The row is then flagged `zero_as_missing` and the raw zeros are kept alongside (section 7). Example: at Yering, zero-turbidity readings carried WMIS quality code 161 and were excluded (Jahan's database review). Equivalent evidence is still needed for Lake Lookout and Avoca River @ Quambatook.
- A single 0 on a row whose other values are real is kept and flagged `suspect_zero` for review.
- Values outside the plausible range are flagged. They are never deleted or overwritten.

**Evidence:**
- 663 rows have all three values at 0. One more row (Thomson Reservoir, 1992-04-22) has pH = 0 with real values elsewhere. No pH values fall between 0 and 4.
- 111 rows have turbidity above 500 (about 0.3%), probably real high-flow events.
- The 663 zero rows come from two stations in 2024 (section 6).

---

## 6. Date gaps and sampling frequency

- Each monitoring location records its **expected sampling frequency**: daily for the 44 stations with daily records, irregular for the reservoirs. Whether the original measurements were taken daily is still open (section 8, question 3).
- The data-quality report counts two things separately for each station:
  - **missing dates:** expected dates with no row at all
  - **suspect dates:** dates that have a row, but whose readings are flagged (`all_zero_reading`, `zero_as_missing`, `suspect_zero`)
- Zero-filled periods are counted as suspect dates, never as complete coverage.
- The report lists the start, end and length of each run of missing dates and each run of suspect dates.
- Daily and irregular stations are never mixed in the same gap check.
- If a station's real data ends well before the end of the dataset, flag it `data_ended` and report it as one long gap.
- Stations with a high share of missing readings are flagged `low_coverage`. The threshold (20% is the suggested starting point) must be agreed with the team.

**Evidence:**
- 44 stations with daily records (Lake Lookout @ Bael Bael is one of them) have exactly 731 rows each, one per day from 2023-01-01 to 2024-12-31. This shows daily coverage in the export. Whether the original measurements were taken daily, or averaged or gap-filled upstream, is still an open question.
- Rows at these 44 stations are all timestamped `00:00:00`. Reservoir rows have real times (for example `11:40:00`).
- Thomson Reservoir has 46 irregular readings (1991 to 1994). O'Shannassy Reservoir has 129 readings.
- **Lake Lookout @ Bael Bael:** last non-zero reading 2024-01-18, followed by 348 all-zero rows (383 non-zero rows out of 731). Missing dates: 0. Suspect dates: 348.
- **Avoca River @ Quambatook:** last non-zero reading 2024-02-20, followed by 315 all-zero rows (416 non-zero rows out of 731). Missing dates: 0. Suspect dates: 315.

---

## 7. Quality flags and audit trail

**Current:** the `Final_Data` schema (PR #62) has no quality-flag or original-value columns. Until the design below is agreed, flags are produced as a report output: the data-quality report script writes them to `data_quality_report/output/flagged_rows.csv` (one row per flagged `record_id`). Nothing in `Final_Data` is changed.

**Proposed** (to be agreed with the ETL owner and implemented in a follow-up PR):
- `Final_Data` is not edited. Its values stay as loaded, so it remains the record of the original values.
- Flags are stored in a separate table, `data_quality_flags`, with one row per flag:
  - `record_id` (the `Final_Data` row it refers to), `source_id`, `measurement_datetime`
  - `field` (for example `ph`, or `row` for a flag on the whole row) and `flag` (a name from the table below)
  - `original_value` (copied from `Final_Data`) and `cleaned_value` (NULL when the value is set to missing, for example `zero_as_missing`)
  - `flagged_at` and `etl_run_id`, so each flag can be traced to the ETL run that created it
- Cleaned data for analysis is built from `Final_Data` plus `data_quality_flags` in the development database, never by overwriting `Final_Data`.
- Every change or concern gets a flag. Nothing is changed silently.

| Flag | Meaning |
|---|---|
| `all_zero_reading` | `ph`, `temperature` and `turbidity` all 0; raw values kept, cause not yet confirmed |
| `zero_as_missing` | all-zero row confirmed as no valid reading (original records or quality codes); values set to NULL, raw zeros kept |
| `suspect_zero` | lone zero, kept, needs review |
| `extreme_value` | turbidity above 500, kept |
| `constant_value` | same value repeated for a whole station, likely a placeholder |
| `low_coverage` | station missing more than the agreed share of readings |
| `data_ended` | station's real data stops before the dataset ends |
| `below_detection_limit` | value reported below the detection limit (future sources) |
| `duplicate_timestamp` | another row has the same `source_id` and the same moment after timestamps are normalised |
| `conflicting_duplicate` | another row with the same `source_id` and `measurement_datetime` had different values; that row is in `duplicate_readings` |

---

## 8. Open questions for the team

1. Which file is the canonical development source, and what is its exact location? (Pre-sprint agreement, Jahan.) *Reviewer has no answer yet.*
2. Why are Lake Lookout and Avoca River @ Quambatook zero-filled in 2024? Do the original WMIS records carry a quality code for these rows, as code 161 did at Yering? Until this is confirmed, the rows stay flagged `all_zero_reading` with raw values kept.
3. The 44 stations with daily records show one row per day in the export. Were the original measurements taken daily, or were they averaged or gap-filled?
4. What timezone is `measurement_datetime` in?
5. Are alkalinity values at the few varying stations real measurements, and what is the unit?
6. What are the confirmed units for turbidity, alkalinity and temperature?
7. Do the proposed plausible ranges and the 20% `low_coverage` threshold match what the Product Owner and mentor expect?
8. Should `colour` (100% empty) be dropped from `Final_Data` or kept for future data? A reviewer suggests dropping it. Note that the Australian Drinking Water Guidelines do list true colour (15 HU or less), so it could be useful if a source provides it later.

---

## Changelog

- v0.1 (Sprint 1): first draft based on read-only checks of `Final_Data`.
- v0.2 (PR #67 review): units confirmed and written in past tense, zero/NULL and alkalinity notes added, ranges now show references, file to move to `documentation/`.
- v0.3 (PR #67, Jahan's database review): all-zero rows keep their raw values and are flagged `all_zero_reading` until the cause is confirmed; the gap report counts missing dates and suspect dates separately; wording changed to "46 monitoring locations" and "44 stations with daily records"; conflicting duplicates go to a `duplicate_readings` review table.
- v0.4 (PR #67 review): rules marked Current or Proposed; `measurement_datetime` wording corrected (stored as text today, ETL to convert); quality-flag storage specified as a proposed `data_quality_flags` table; `duplicate_readings` kept as a proposed design for a follow-up PR; schema documentation links from PR #62 kept.
- v0.4 update (Deepthi's review): duplicate detection compares normalised timestamps, so the same moment written in different formats (for example with and without `Z`) is caught; new flag `duplicate_timestamp`.
- v0.4 update (Jahan's review): Section 4 explains how a reviewer retrieves both readings of a conflicting duplicate.

---

## Database Schema Documentation

- [Data Dictionary](docs/schema/data_dictionary.md)
- [Table Relationships](docs/schema/table_relationships.md)
