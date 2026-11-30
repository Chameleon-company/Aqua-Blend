# Aqua Blend – Final_Data Data Dictionary

## 1. Purpose and scope

This document describes the current Supabase table `public."Final_Data"` using the schema metadata, constraints and aggregate profiling results supplied from the project's Supabase database.

The table stores water-source information and water-quality measurements. The supplied database snapshot contains **32,339 records** across **46 distinct water sources** and five source types.

This document describes `Final_Data` specifically. Backup, processed, duplicate and staging tables are separate database objects and may have different schemas.

## 2. Table overview

| Property | Value |
|---|---|
| Schema | `public` |
| Table | `Final_Data` |
| Number of columns | 13 |
| Records in supplied profile | 32,339 |
| Distinct sources | 46 |
| Primary key | `record_id` |
| Unique constraint | (`source_id`, `measurement_datetime`) |
| Foreign keys reported | None |

## 3. Column data dictionary

| Column | PostgreSQL type | Nullable | Default | Description |
|---|---|---:|---|---|
| `record_id` | `bigint` | No | None | Unique identifier for each measurement record. Primary key. |
| `source_id` | `text` | No | None | Identifier of the water source. |
| `source_name` | `text` | No | None | Name of the water source. |
| `source_type` | `text` | No | None | Water-source category, such as creek, drain, lake, on-stream reservoir or river. |
| `capacity_ml` | `numeric` | Yes | None | Water-source capacity value. Confirm the precise unit and business definition with the data owner. |
| `measurement_datetime` | `text` | No | None | Date and time associated with the measurement. Stored as text in the current table. |
| `cost_per_ml` | `numeric` | Yes | None | Cost per megalitre value. Confirm currency and calculation basis with the data owner. |
| `ph` | `numeric` | Yes | None | pH measurement of the water. |
| `alkalinity` | `numeric` | Yes | None | Alkalinity measurement. Confirm unit and measurement method. |
| `turbidity` | `numeric` | Yes | None | Turbidity measurement. Confirm unit and measurement method. |
| `created_at` | `timestamp with time zone` (`timestamptz`) | No | `now()` | Timestamp recording when the row was created in the database. |
| `colour` | `numeric` | Yes | None | Water colour measurement. Confirm scale and unit. |
| `temperature` | `numeric` | Yes | None | Water temperature measurement. Confirm unit, such as degrees Celsius, with the data owner. |

`NULL` means that a value is not available in the row. It must not automatically be interpreted as zero.

## 4. Keys and constraints

### Primary key

- `record_id` is the primary key (`sources_pkey`).
- The column is `bigint` and is not nullable.

### Unique constraint

The table has the unique constraint `unique_source_measurement` across:
- `source_id`
- `measurement_datetime`

This prevents two rows from having the same source identifier and measurement datetime combination.

### Foreign keys

No foreign-key constraint was reported for `Final_Data` in the supplied Supabase constraint query.

The supplied metadata does not establish a database-enforced relationship between `Final_Data.source_id` and `WaterSources.Id` or `sources.source_id`. Do not document either as a foreign key unless further schema evidence confirms it.

## 5. Dataset profile by source type

| Source type | Records | Distinct sources | First measurement | Last measurement |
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

- `ph` and `turbidity` have values in all records in the supplied snapshot.
- `colour` is missing in all 32,339 records.
- `capacity_ml` and `cost_per_ml` are populated in 906 records each.
- `temperature` is missing in 3,830 records.
- `alkalinity` is missing in 29,240 records. The missingness is not evenly distributed: all creek, drain and lake records lack alkalinity, while all reservoir records have it.
- Missing values should not be replaced with zero unless an approved data-cleaning or domain rule explicitly requires that treatment.

## 7. Data handling recommendations

1. Validate the format of `measurement_datetime`. It is currently `text`, so parse and validate it before date arithmetic, chronological comparisons or time-series analysis.
2. Consider standardising `measurement_datetime` to a timestamp type through a reviewed migration, while preserving original values or an audit trail if required.
3. Treat `colour` as unavailable in the supplied snapshot; do not use it as an observed measurement without additional data.
4. Investigate why `capacity_ml` and `cost_per_ml` are populated for only 906 records. Confirm whether this is expected for selected sources or reflects incomplete ingestion.
5. Account for source-dependent missingness when using `alkalinity`. Analyses based only on rows with alkalinity may not represent all source types.
6. Confirm measurement units, valid ranges, methods and cost currency with the data owner. The database column types alone do not establish these business definitions.
7. Re-run the profiling queries after future data ingestion or cleaning changes. The counts in this document describe the supplied snapshot and may change.

## 8. Source and limitations

This document is based on:
- Supabase `information_schema.columns` output for `public."Final_Data"`.
- Supabase primary-key, unique-constraint and foreign-key query output.
- Aggregate counts grouped by `source_type`.
- Aggregate missing-value counts for the listed measurement and cost columns.

Descriptions of business meaning and units are provisional where they cannot be established from the supplied schema and profiling output. Confirm them with the project data owner before treating them as formal definitions.
