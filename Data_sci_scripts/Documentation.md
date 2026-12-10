# Data-Wrangling Conventions (Task 29 - DRAFT v0.4)

**Team:** Data Engineering (`Data_sci_scripts/`)
**Author:** Mukesh Epuri (Data Quality)
**Status:** Draft v0.4, updated after the third PR review. To be finalised in Sprint 2 together with Task 30 (missing-data, date-gap and sampling-frequency report).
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
- **Timestamps are normalised before they are compared.** The ETL converts every `measurement_datetime` to one standard form first: ISO 8601 text with or without a timezone is accepted, values with a timezone are converted to UTC, and values without one are treated as UTC until the source timezone is confirmed (section 8, question 4).
