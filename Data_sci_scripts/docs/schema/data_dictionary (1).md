# Aqua Blend – Final_Data Data Dictionary

## 1. Purpose and scope

This document describes the current Supabase table `public."Final_Data"` using the schema metadata, constraints and aggregate profiling results supplied for the project.

The supplied snapshot contains **32,339 records across 46 monitoring locations** and five source types. These 46 monitoring locations are distinct from the three sources configured for the MILP model.

This document describes `Final_Data` specifically. Backup, processed, duplicate and staging tables are separate database objects and may have different schemas.

## 2. Table overview

| Property | Value |
|---|---|
| Schema | `public` |
| Table | `Final_Data` |
| Number of columns | 13 |
| Records in supplied profile | 32,339 |
| Monitoring locations | 46 |
| Primary key column | `record_id` |
| Primary-key constraint name returned by supplied query | `sources_pkey` |
| Unique constraint | (`source_id`, `measurement_datetime`) |
| Foreign keys reported | None |

### Primary-key constraint name clarification

The supplied Supabase constraint results identify `record_id` on `public."Final_Data"` as the primary key under the constraint name `sources_pkey`. The database also contains a separate table named `public.sources`, whose primary key is `source_id`.

These are separate table constraints. The name `sources_pkey` on `Final_Data.record_id` should not be interpreted as evidence that `Final_Data` references the `sources` table. The supplied constraint results show no foreign key on `Final_Data`.

The constraint name is recorded as it appeared in the supplied query output. To independently confirm it, inspect `pg_constraint` and verify both the owning relation/table and the constraint name.

## 3. Column data dictionary

| Column | PostgreSQL type | Nullable | Default | Description |
|---|---|---:|---|---|
| `record_id` | `bigint` | No | None | Unique identifier for each measurement record. Primary key. |
| `source_id` | `text` | No | None | Identifier of the monitoring location. |
| `source_name` | `text` | No | None | Name of the monitoring location. |
| `source_type` | `text` | No | None | Water-source category, such as creek, drain, lake, on-stream reservoir or river. |
| `capacity_ml` | `numeric` | Yes | None | Capacity value associated with the monitoring location. Confirm the precise unit and business definition with the data owner. |
| `measurement_datetime` | `text` | No | None | Date and time associated with the measurement. Stored as text in the current table. |
| `cost_per_ml` | `numeric` | Yes | None | Cost-per-megalitre value. Confirm currency and calculation basis with the data owner. |
| `ph` | `numeric` | Yes | None | pH measurement of the water. |
| `alkalinity` | `numeric` | Yes | None | Alkalinity measurement. Confirm unit and measurement method. |
| `turbidity` | `numeric` | Yes | None | Turbidity measurement. Confirm unit and measurement method. |
| `created_at` | `timestamp with time zone` (`timestamptz`) | No | `now()` | Timestamp recording when the row was created in the database. |
| `colour` | `numeric` | Yes | None | Water colour measurement. Confirm scale and unit. |
| `temperature` | `numeric` | Yes | None | Water temperature measurement. Confirm unit with the data owner. |

`NULL` means that a value is not available in the row. It must not automatically be interpreted as zero.

## 4. Keys and constraints

### Primary key

- `record_id` is the primary-key column and is not nullable.
- The supplied constraint query reports the constraint name as `sources_pkey` for `public."Final_Data"`.
- The separate `public.sources` table has `source_id` as its primary key. Do not confuse the two tables or their primary-key columns.

### Unique constraint

The table has the unique constraint `unique_source_measurement` across `source_id` and `measurement_datetime`. This prevents two rows from having the same monitoring-location identifier and measurement datetime combination.

### Foreign keys

No foreign-key constraint was reported for `Final_Data` in the supplied Supabase constraint query.

The supplied metadata does not establish a database-enforced relationship between `Final_Data.source_id` and `WaterSources.Id` or `sources.source_id`. Do not document either as a foreign key unless further schema evidence confirms it.

## 5. Dataset profile by source type

| Source type | Records | Monitoring locations | First measurement | Last measurement |
|---|---:|---:|---|---|
| Surface Water (Creek) | 5,117 | 7 | 2023-01-01 00:00:00 | 2024-12-31 00:00:00 |
| Surface Water (Drain) | 3,655 | 5 | 2023-01-01 00:00:00 | 2024-12-31 00:00:00 |
| Surface Water (Lake) | 2,193 | 3 | 2023-01-01 00:00:00 | 2024-12-31 00:00:00 |
| Surface Water (On-stream Reservoir) | 175 | 2 | 1991-02-14 11:40:00 | 2025-12-19 11:04:00 |
| Surface Water (River) | 21,199 | 29 | 2023-01-01 00:00:00 | 2024-12-31 00:00:00 |
| **Total** | **32,339** | **46** | | |

The overall earliest and latest measurement timestamps in the supplied profile are 1991-02-14 11:40:00 and 2025-12-19 11:04:00.

## 6. Missing-value profile

The following values were returned by the supplied query against `public."Final_Data"`.

| Column | Missing records | Missing percentage | Non-missing records |
|---|---:|---:|---:|
| `capacity_ml` | 31,433 | 97.20% | 906 |
| `cost_per_ml` | 31,433 | 97.20% | 906 |
| `colour` | 32,339 | 100.00% | 0 |
| `temperature` | 3,830 | 11.84% | 28,509 |
| `ph` | 0 | 0.00% | 32,339 |
| `turbidity` | 0 | 0.00% | 32,339 |
| `alkalinity` | 29,240 | 90.43% | 3,099 |

### pH zero-value quality check

The supplied export contains **664 rows where `ph = 0`**. These rows are counted as present in the missing-value profile because zero is a stored value, not `NULL`. However, the 664 zero readings still require a separate data-quality check to determine whether they are valid measurements, placeholders or data-entry/processing issues. They should not be silently converted to `NULL` or removed without an agreed validation rule.

### Missing alkalinity by source type

| Source type | Records | Missing alkalinity |
|---|---:|---:|
| Surface Water (Creek) | 5,117 | 5,117 |
| Surface Water (Drain) | 3,655 | 3,655 |
| Surface Water (Lake) | 2,193 | 2,193 |
| Surface Water (On-stream Reservoir) | 175 | 0 |
| Surface Water (River) | 21,199 | 18,275 |
| **Total** | **32,339** | **29,240** |

### Data-quality observations

- `ph` and `turbidity` have non-NULL values in all records in the supplied snapshot.
- The 664 rows with `ph = 0` are present values for the missing-value calculation, but need a separate quality check.
- `colour` is missing in all 32,339 records.
- `capacity_ml` and `cost_per_ml` are populated in 906 records each.
- `temperature` is missing in 3,830 records.
- `alkalinity` is missing in 29,240 records. All creek, drain and lake records lack alkalinity, while all reservoir records have it.
- Missing values should not be replaced with zero unless an approved data-cleaning or domain rule explicitly requires that treatment.

## 7. Data handling recommendations and units to confirm

1. Validate the format of `measurement_datetime`. It is currently `text`, so parse and validate it before date arithmetic, chronological comparisons or time-series analysis.
2. Consider standardising `measurement_datetime` to a timestamp type through a reviewed migration, while preserving original values or an audit trail if required.
3. Investigate the 664 rows with `ph = 0` and agree on a domain-validity rule before deciding how to handle them.
4. Treat `colour` as unavailable in the supplied snapshot; do not use it as an observed measurement without additional data.
5. Investigate why `capacity_ml` and `cost_per_ml` are populated for only 906 records.
6. Account for location-dependent missingness when using `alkalinity`.
7. Confirm these business definitions and units with the data owner: `capacity_ml`, `cost_per_ml` (including currency and calculation basis), `alkalinity`, `turbidity`, `colour` (including scale), and `temperature`. Confirm measurement methods and valid ranges for water-quality fields, including `ph`.
8. Re-run the profiling queries after future data ingestion or cleaning changes. The counts in this document describe the supplied snapshot and may change.

## 8. Source and limitations

This document is based on:
- Supabase column metadata for `public."Final_Data"`.
- Supabase primary-key, unique-constraint and foreign-key query output.
- Aggregate counts grouped by `source_type`.
- Aggregate missing-value counts for the listed measurement and cost columns.
- The supplied export check reporting 664 rows with `ph = 0`.

Descriptions of business meaning and units are provisional where they cannot be established from the supplied schema and profiling output. Confirm them with the project data owner before treating them as formal definitions. The `sources_pkey` constraint-name attribution is recorded as it appeared in the supplied constraint results and should be independently checked against the live catalog if the naming remains in question.
