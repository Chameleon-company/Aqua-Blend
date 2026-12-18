# AquaBlend Sprint 2 – Task 28: ERD Consistency Verification

## 1. Purpose

This document records the consistency review between:

- `erd.md` – the Sprint 2 consolidated ERD.
- `data_dictionary.md` – the Sprint 1 data and pipeline dictionary.
- `table_relationships.md` – the database primary-key, foreign-key and unique-constraint inventory.

The review checks that the documents describe the same database objects, distinguish enforced foreign keys from conceptual associations, and do not claim unverified nullability or referential actions.

This is a review-ready verification record based on the supplied project documents and Supabase results. Items marked pending require confirmation before the schema can be called fully verified.

## 2. Documents and evidence reviewed

| Source | Role in this review |
|---|---|
| `data_dictionary.md` | Describes source-view fields, canonical `ScenarioData` structures and application table summaries. |
| `table_relationships.md` | Provides the latest supplied Supabase PK, FK, unique-constraint and selected nullability inventory. |
| `erd.md` | Consolidates the reported relationships and separately identifies `Final_Data`. |
| Supabase results supplied for the project | Provide reported PKs, FKs, unique constraints, six previously confirmed nullable FK columns, and the FK constraint names/definitions reproduced in Section 7. |
| `Final_Data` schema and data profile supplied for the project | Provide the physical columns, nullability, record count and selected data-quality findings. |

The current `data_dictionary.md` version retrieved for this review states that the physical `Final_Data` schema is not verified or included and points to a separate `Final_Data_schema.md`. The `Final_Data` schema supplied separately for this project contains physical column definitions. This difference must be reconciled in the Sprint 1 dictionary before the documentation set is considered fully aligned.

## 3. Consistency results

| Check | Expected rule | Finding | Status |
|---|---|---|---|
| Application PK inventory | ERD entity keys must agree with relationship inventory. | The ERD uses the PKs listed in the supplied relationship inventory for the included application and monitoring tables. | Aligned with supplied evidence |
| Application FK inventory | Every ERD FK line must appear in the relationship inventory. | The ERD includes the logical FK relationships listed in the latest supplied `table_relationships.md`. | Aligned with supplied evidence |
| `milp_model_output` optional FKs | Confirmed nullable FKs must be optional in the ERD. | `origin_run_id`, `scenario_db_id` and `input_id` are nullable and use optional parent-reference markers in the diagram. | Aligned |
| `milp_ai_output` optional FK | Confirmed nullable FK must be optional in the ERD. | `origin_run_id` is nullable and uses an optional parent-reference marker in the diagram. | Aligned |
| `Runs` self-references | Each reuse FK must be separate and optional. | `ReusedMilpFromRunId` and `ReusedAiFromRunId` are separate and nullable. | Aligned |
| Other FK nullability | Missing evidence must not be interpreted as `NOT NULL`. | Other FK columns remain marked “Not supplied”. | Pending live verification |
| `Final_Data` PK | Both documents must identify the same key. | `record_id` is reported as the PK; the reported constraint name is `sources_pkey`. | Aligned with supplied result; ownership check pending |
| `Final_Data` unique key | Both documents must list the same columns. | `unique_source_measurement` covers (`source_id`, `measurement_datetime`). | Aligned |
| `Final_Data` relationships | Do not infer an FK from matching column names. | No FK from `Final_Data.source_id` to `sources.source_id` or `WaterSources.Id` was reported. | Aligned |
| `sources` and readings | Show the separately reported monitoring FK. | `water_quality_readings.source_id` references `sources.source_id`. | Aligned |
| `Final_Data` physical columns | Dictionary and ERD should describe the same physical schema. | The retrieved dictionary says the physical schema is not included, while a separate schema definition was supplied. | Update required |
| Monitoring-location wording | Use the correct project term. | The supplied data profile identifies 46 monitoring locations, not 46 distinct water sources. | Use “46 monitoring locations” |
| pH zero values | Distinguish zero values from NULL values. | 664 records have `ph = 0`; they require a quality check and are not NULL according to the supplied profile. | Include as data-quality note |
| Timestamp types | Do not conflate text and timestamp columns. | `measurement_datetime` is `text`; `created_at` is `timestamptz`. | Aligned in ERD; dictionary should retain both types |
| Physical units | Do not infer units from numeric SQL types. | Definitions for six numeric fields still require data-owner confirmation. | Pending data-owner confirmation |
| Referential actions | Do not claim cascade or restrict without evidence. | The supplied constraint output does not establish all delete/update actions. | Pending catalog/migration review |

## 4. Required consistency updates

### 4.1 Reconcile the `Final_Data` dictionary entry

The retrieved `data_dictionary.md` describes the source-view contract and canonical pipeline fields, but it does not include the physical `Final_Data` table definition. The separate schema supplied for the project identifies these columns:

| Column | Type | Nullability |
|---|---|---|
| `record_id` | `bigint` | NOT NULL; primary key |
| `source_id` | `text` | NOT NULL |
| `source_name` | `text` | NOT NULL |
| `source_type` | `text` | NOT NULL |
| `capacity_ml` | `numeric` | NULL |
| `measurement_datetime` | `text` | NOT NULL |
| `cost_per_ml` | `numeric` | NULL |
| `ph` | `numeric` | NULL |
| `alkalinity` | `numeric` | NULL |
| `turbidity` | `numeric` | NULL |
| `created_at` | `timestamptz` | NOT NULL; default `now()` |
| `colour` | `numeric` | NULL |
| `temperature` | `numeric` | NULL |

Add this physical table definition to the data dictionary or link clearly to a maintained `Final_Data_schema.md`. Keep it distinct from the loader's `source_model_inputs` view contract. The loader contract and physical table are not automatically the same schema.

### 4.2 Monitoring-location wording

Use “46 monitoring locations” wherever describing the supplied data profile. Do not use “46 distinct water sources”. The project information supplied for this review separately states that three water sources are configured for MILP.

### 4.3 pH zero-value note

The supplied data-quality profile reports 664 rows with `ph = 0`. A NULL count does not classify zero as missing. Record these values as requiring quality validation; do not automatically replace them with NULL or treat them as valid measurements without confirmation.

### 4.4 Nullable foreign keys

The following six child FK columns are confirmed nullable and must remain optional:

- `milp_model_output.origin_run_id` → `Runs.Id`
- `milp_model_output.scenario_db_id` → `Scenarios.Id`
- `milp_model_output.input_id` → `milp_model_input.id`
- `milp_ai_output.origin_run_id` → `Runs.Id`
- `Runs.ReusedMilpFromRunId` → `Runs.Id`
- `Runs.ReusedAiFromRunId` → `Runs.Id`

Do not mark the other FK columns mandatory until the live catalog query confirms their `NOT NULL` status.

### 4.5 Separate `Runs` reuse relationships

Keep the two self-references distinct:

- `ReusedMilpFromRunId`: earlier run that supplied the MILP result.
- `ReusedAiFromRunId`: earlier run that supplied the AI result.

A generic `reused_by` arrow may be mentioned only as a historical label that represented both relationships. The final ERD should show both separately.

### 4.6 Keep `Final_Data` separate from `sources`

The supplied evidence reports:

- `Final_Data.record_id` as the primary-key column, with the constraint name `sources_pkey`.
- `sources.source_id` as the primary key of the separate `sources` table.
- `unique_source_measurement` on (`Final_Data.source_id`, `Final_Data.measurement_datetime`).
- No reported FK from `Final_Data.source_id` to `sources.source_id` or `WaterSources.Id`.
- A separate FK from `water_quality_readings.source_id` to `sources.source_id`.

Do not use the shared word “sources” in the constraint name as evidence of a relationship between `Final_Data` and `sources`.

### 4.7 Timestamp representation

`Final_Data.measurement_datetime` is `text`; `Final_Data.created_at` is `timestamptz`. Preserve these different types in the dictionary. Any conversion of `measurement_datetime` requires validation of the stored text formats and timezone assumptions.

### 4.8 Units and business definitions

The database types do not establish the business units. Confirm the following with the data owner before describing them as authoritative:

- `capacity_ml`: exact unit and business definition.
- `cost_per_ml`: currency and calculation basis.
- `alkalinity`: unit and measurement method.
- `turbidity`: unit and measurement method.
- `colour`: scale and unit.
- `temperature`: unit and measurement method.

## 5. Foreign-key nullability verification query

Run this query in the Supabase SQL Editor to inspect all FK child columns in the `public` schema. It returns one row per paired column, including composite foreign keys.

```sql
SELECT
    child_ns.nspname AS child_schema,
    child.relname AS child_table,
    child_col.attname AS child_column,
    parent_ns.nspname AS parent_schema,
    parent.relname AS parent_table,
    parent_col.attname AS parent_column,
    child_col.attnotnull AS child_column_not_null,
    NOT child_col.attnotnull AS child_column_nullable,
    con.conname AS constraint_name,
    pg_get_constraintdef(con.oid) AS constraint_definition
FROM pg_constraint con
JOIN pg_class child
    ON child.oid = con.conrelid
JOIN pg_namespace child_ns
    ON child_ns.oid = child.relnamespace
JOIN pg_class parent
    ON parent.oid = con.confrelid
JOIN pg_namespace parent_ns
    ON parent_ns.oid = parent.relnamespace
JOIN LATERAL unnest(con.conkey) WITH ORDINALITY AS child_key(attnum, ord)
    ON TRUE
JOIN LATERAL unnest(con.confkey) WITH ORDINALITY AS parent_key(attnum, ord)
    ON parent_key.ord = child_key.ord
JOIN pg_attribute child_col
    ON child_col.attrelid = child.oid
   AND child_col.attnum = child_key.attnum
JOIN pg_attribute parent_col
    ON parent_col.attrelid = parent.oid
   AND parent_col.attnum = parent_key.attnum
WHERE con.contype = 'f'
  AND child_ns.nspname = 'public'
ORDER BY child.relname, child_col.attname, con.conname;
```

Compare the results with the FK inventory in `table_relationships.md` and Section 4. If project tables exist outside `public`, run an equivalent check for those schemas too.

## 6. Primary-key constraint ownership verification query

Run this query to confirm which table owns `sources_pkey` and which column or columns it covers.

```sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    con.conname AS constraint_name,
    pg_get_constraintdef(con.oid) AS constraint_definition
FROM pg_constraint con
JOIN pg_class tbl
    ON tbl.oid = con.conrelid
JOIN pg_namespace ns
    ON ns.oid = tbl.relnamespace
WHERE con.contype = 'p'
  AND con.conname = 'sources_pkey'
ORDER BY ns.nspname, tbl.relname;
```

Use the returned schema, table and definition to confirm the attribution to `Final_Data.record_id`. Do not identify a constraint by its name alone.


## 7. Duplicate FK constraint findings from supplied Supabase output

The user-supplied `pg_constraint` output contains multiple FK constraints on the same child-column/parent-column relationship. The table below records the definitions exactly as reported. These are **physical constraint findings**, not additional logical relationships to draw in the ERD.

### 7.1 Same relationship with conflicting referential actions

| Child table | Child column | Referenced column | Constraint(s) and reported action |
|---|---|---|---|
| `Runs` | `AiOutputId` | `milp_ai_output.id` | `FK_Runs_milp_ai_output_AiOutputId` — `ON DELETE RESTRICT`; `fk_runs_ai_output` — `ON DELETE SET NULL` |
| `Runs` | `MilpInputId` | `milp_model_input.id` | `FK_Runs_milp_model_input_MilpInputId` — `ON DELETE RESTRICT`; `fk_runs_milp_input` — `ON DELETE SET NULL` |
| `Runs` | `MilpOutputId` | `milp_model_output.id` | `FK_Runs_milp_model_output_MilpOutputId` — `ON DELETE RESTRICT`; `fk_runs_milp_output` — `ON DELETE SET NULL` |
| `Runs` | `ReusedAiFromRunId` | `Runs.Id` | `FK_Runs_Runs_ReusedAiFromRunId` — `ON DELETE RESTRICT`; `fk_runs_reused_ai_from_run` — `ON DELETE SET NULL` |
| `Runs` | `ReusedMilpFromRunId` | `Runs.Id` | `FK_Runs_Runs_ReusedMilpFromRunId` — `ON DELETE RESTRICT`; `fk_runs_reused_milp_from_run` — `ON DELETE SET NULL` |
| `milp_model_input` | `run_id` | `Runs.Id` | `FK_milp_model_input_Runs_run_id` — `ON DELETE RESTRICT`; `fk_milp_model_input_run` — `ON DELETE CASCADE` |
| `milp_ai_output` | `origin_run_id` | `Runs.Id` | `FK_milp_ai_output_Runs_origin_run_id` — `ON DELETE RESTRICT`; `fk_milp_ai_output_origin_run` — `ON DELETE SET NULL` |
| `milp_model_output` | `origin_run_id` | `Runs.Id` | `FK_milp_model_output_Runs_origin_run_id` — `ON DELETE RESTRICT`; `fk_milp_model_output_origin_run` — `ON DELETE SET NULL` |

The supplied definitions differ in their `ON DELETE` action for each row above. The output alone does not tell us which action is intended by the project design. In particular, `RESTRICT` and `SET NULL` (or `CASCADE`) should not be treated as interchangeable.

### 7.2 Repeated constraints with matching definitions

| Child table | Child column | Referenced column | Constraints reported | Reported definition |
|---|---|---|---|---|
| `milp_ai_output` | `milp_output_id` | `milp_model_output.id` | `FK_milp_ai_output_milp_model_output_milp_output_id`; `fk_milp_ai_output_milp_output` | `ON DELETE RESTRICT` |
| `milp_ai_output` | `scenario_id` | `Scenarios.Id` | `FK_milp_ai_output_Scenarios_scenario_id`; `fk_milp_ai_output_scenario` | `ON DELETE RESTRICT` |
| `milp_model_input` | `scenario_id` | `Scenarios.Id` | `FK_milp_model_input_Scenarios_scenario_id`; `fk_milp_model_input_scenario` | `ON DELETE RESTRICT` |
| `milp_model_output` | `input_id` | `milp_model_input.id` | `FK_milp_model_output_milp_model_input_input_id`; `fk_milp_model_output_input` | `ON DELETE RESTRICT` |
| `milp_model_output` | `scenario_db_id` | `Scenarios.Id` | `FK_milp_model_output_Scenarios_scenario_db_id`; `fk_milp_model_output_scenario` | `ON DELETE RESTRICT` |

These are repeated FK definitions in the supplied output. Confirm their full definitions, including update actions, match in the live catalog before treating them as exact physical duplicates.

### 7.3 Interpretation and required action

- The ERD should show each logical child-column-to-parent-column relationship once. Do not draw duplicate arrows merely because more than one database constraint enforces the same relationship.
- Keep the constraint names and their reported actions in this verification record so the mentor/database owner can review the physical schema.
- Do not drop, rename, or alter any constraint based only on this report.
- Ask the mentor/database owner to decide whether duplicate constraints should remain or whether a controlled cleanup/migration is appropriate.
- For conflicting actions, obtain an explicit design decision and check the Entity Framework models and migration history before any change.
- Until reviewed, describe the actions as “reported in the supplied catalog output; conflicting definitions require review”, not as a single agreed referential-action policy.

### 7.4 Nullability is a separate check

The FK constraint output supplied here does not include child-column nullability. It therefore does not establish whether the remaining FK columns are nullable or `NOT NULL`. Retain the six previously confirmed nullable columns as optional; leave all other nullability values as “Not supplied” until the nullability query results are provided. Do not infer nullability from `ON DELETE SET NULL` or `ON DELETE RESTRICT`.

## 8. Task 28 acceptance checklist

| Verification item | Current status |
|---|---|
| ERD includes the logical FKs listed in the latest supplied relationship inventory. | Aligned with supplied evidence |
| Six confirmed nullable FK columns are identified as optional in the inventory and diagram. | Aligned |
| Two `Runs` self-references are separately identified. | Aligned |
| Unknown FK nullability is not labelled mandatory. | Aligned; live check pending |
| `Final_Data` is kept separate from `sources` and `WaterSources`. | Aligned |
| `water_quality_readings` → `sources` is shown. | Aligned |
| `Final_Data` PK and unique key agree with supplied constraint results. | Aligned; PK ownership check pending |
| Physical `Final_Data` schema is included in or linked from `data_dictionary.md`. | Update required |
| “46 monitoring locations” wording is used. | Required wording for profile references |
| 664 rows with `ph = 0` are explained. | Required data-quality note |
| `measurement_datetime` and `created_at` retain their different types. | Aligned in ERD; dictionary update/check required |
| Units and business definitions are confirmed. | Pending data-owner confirmation |
| Duplicate FK constraints are inventoried, including matching definitions and conflicting referential actions. | Inventoried from supplied output; mentor/database-owner decision pending |
| Conflicting `ON DELETE` actions are resolved or explicitly accepted by the database owner. | Pending mentor/database-owner review |
| Live FK nullability is checked for all relationships. | Pending Supabase query |

## 9. Conclusion

The ERD and the latest supplied relationship inventory are aligned for the logical FK relationships and the six nullable columns supported by the supplied evidence. The diagram uses optional parent-reference markers for the four nullable model-output relationships and retains separate optional markers for both `Runs` reuse relationships. The two `Runs` reuse relationships are kept separate, and `Final_Data` is not incorrectly linked to `sources` or `WaterSources`.

The supplied FK constraint output has now been reviewed and the repeated constraints are explicitly inventoried. It identifies eight child-column relationships with conflicting `ON DELETE` actions and five repeated relationships with matching reported `ON DELETE RESTRICT` definitions. These findings require mentor/database-owner review; no constraint should be changed from this documentation alone. The documentation set is still not fully verified: nullability for the remaining FK columns has not been provided, `sources_pkey` ownership still requires the Section 6 query result, and the physical `Final_Data` schema must be added to the data dictionary. Complete these checks and record the mentor's decision before marking Task 28 fully verified.

## 10. Repository location

Save this file as:

`Data_sci_scripts/docs/schema/task28_erd_consistency_verification.md`

Save the Task 26 ERD as:

`Data_sci_scripts/docs/schema/erd.md`

Keep both files alongside `data_dictionary.md` and `table_relationships.md`.
