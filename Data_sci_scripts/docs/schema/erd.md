# AquaBlend Sprint 2 – Task 26: Final Entity Relationship Diagram

## 1. Purpose

This document consolidates the database relationships reported in the supplied Supabase constraint results and the current `table_relationships.md`. It presents the application schema and the separate monitoring-data tables without inventing foreign keys from matching column names.

The document is prepared for mentor review. It is not a substitute for a fresh Supabase catalog export.

## 2. Evidence and scope

The ERD uses:

- The supplied Supabase primary-key, foreign-key and unique-constraint results.
- The six previously supplied FK nullability confirmations.
- The supplied FK constraint-name/definition output, including repeated constraints and conflicting `ON DELETE` actions.
- The latest supplied `table_relationships.md` (`table_relationships(3).md`).
- The `Final_Data` column definition and data-quality information previously supplied for the project.

`Final_Data` is shown as a separate table. The supplied constraints do not report a foreign key from `Final_Data.source_id` to either `sources.source_id` or `WaterSources.Id`.

## 3. Consolidated ERD

```mermaid
erDiagram
    Scenarios {
        int Id PK
    }
    Runs {
        int Id PK
        int ScenarioId FK
        int ReusedMilpFromRunId FK
        int ReusedAiFromRunId FK
        uuid MilpInputId FK
        uuid MilpOutputId FK
        uuid AiOutputId FK
    }
    OptimisationResults {
        int Id PK
        int ScenarioId FK
        int RunId FK
    }
    milp_model_input {
        uuid id PK
        int run_id FK UK
        int scenario_id FK
    }
    milp_model_output {
        uuid id PK
        int origin_run_id FK
        int scenario_db_id FK
        uuid input_id FK
    }
    milp_ai_output {
        uuid id PK
        int origin_run_id FK
        int scenario_id FK
        uuid milp_output_id FK
    }
    WaterSources {
        int Id PK
    }
    Plants {
        int Id PK
    }
    DemandZones {
        int Id PK
    }
    SourcePlantLinks {
        int Id PK
        int SourceId FK
        int PlantId FK
    }
    PlantZoneLinks {
        int Id PK
        int PlantId FK
        int ZoneId FK
    }
    QualityProfiles {
        int Id PK
    }
    QualityParameters {
        int Id PK
        int QualityProfileId FK
    }
    sources {
        text source_id PK
    }
    water_quality_readings {
        int record_id PK
        text source_id FK
    }
    Final_Data {
        bigint record_id PK
        text source_id
        text source_name
        text source_type
        numeric capacity_ml
        text measurement_datetime
        numeric cost_per_ml
        numeric ph
        numeric alkalinity
        numeric turbidity
        numeric colour
        numeric temperature
        timestamptz created_at
    }

    Scenarios ||--o{ Runs : has
    Scenarios ||--o{ OptimisationResults : has
    Runs ||--o{ OptimisationResults : has_legacy_result
    Runs ||--o| milp_model_input : has_input
    Scenarios ||--o{ milp_model_input : scopes
    Runs o|--o{ milp_model_output : origin_run
    Scenarios o|--o{ milp_model_output : scenario
    milp_model_input o|--o{ milp_model_output : input
    Runs o|--o{ milp_ai_output : origin_run
    Scenarios ||--o{ milp_ai_output : scopes
    milp_model_output ||--o{ milp_ai_output : informs
    WaterSources ||--o{ SourcePlantLinks : supplies
    Plants ||--o{ SourcePlantLinks : receives
    Plants ||--o{ PlantZoneLinks : serves
    DemandZones ||--o{ PlantZoneLinks : receives
    QualityProfiles ||--o{ QualityParameters : defines
    sources ||--o{ water_quality_readings : has_readings
    Runs o|--o{ Runs : reused_milp_from
    Runs o|--o{ Runs : reused_ai_from
```

**Cardinality and nullability note:** the four diagram relationships for `milp_model_output.origin_run_id`, `milp_model_output.scenario_db_id`, `milp_model_output.input_id` and `milp_ai_output.origin_run_id` use optional parent references because those child FK columns were confirmed nullable. The two `Runs` self-references are also shown as optional. For all other FK columns, nullability was not supplied; their mandatory/optional participation must be checked against the live catalog before the diagram is treated as a complete physical-schema cardinality model. `Final_Data` has no relationship line because no FK was reported for it.

## 4. Foreign-key inventory and nullability

| Child table | Foreign-key column | Referenced table.column | Nullability based on supplied evidence |
|---|---|---|---|
| `Runs` | `ScenarioId` | `Scenarios.Id` | Not supplied |
| `OptimisationResults` | `ScenarioId` | `Scenarios.Id` | Not supplied |
| `OptimisationResults` | `RunId` | `Runs.Id` | Not supplied |
| `milp_model_input` | `run_id` | `Runs.Id` | Not supplied |
| `milp_model_input` | `scenario_id` | `Scenarios.Id` | Not supplied |
| `milp_model_output` | `origin_run_id` | `Runs.Id` | Nullable |
| `milp_model_output` | `scenario_db_id` | `Scenarios.Id` | Nullable |
| `milp_model_output` | `input_id` | `milp_model_input.id` | Nullable |
| `milp_ai_output` | `origin_run_id` | `Runs.Id` | Nullable |
| `milp_ai_output` | `scenario_id` | `Scenarios.Id` | Not supplied |
| `milp_ai_output` | `milp_output_id` | `milp_model_output.id` | Not supplied |
| `Runs` | `MilpInputId` | `milp_model_input.id` | Not supplied |
| `Runs` | `MilpOutputId` | `milp_model_output.id` | Not supplied |
| `Runs` | `AiOutputId` | `milp_ai_output.id` | Not supplied |
| `Runs` | `ReusedMilpFromRunId` | `Runs.Id` | Nullable |
| `Runs` | `ReusedAiFromRunId` | `Runs.Id` | Nullable |
| `SourcePlantLinks` | `SourceId` | `WaterSources.Id` | Not supplied |
| `SourcePlantLinks` | `PlantId` | `Plants.Id` | Not supplied |
| `PlantZoneLinks` | `PlantId` | `Plants.Id` | Not supplied |
| `PlantZoneLinks` | `ZoneId` | `DemandZones.Id` | Not supplied |
| `QualityParameters` | `QualityProfileId` | `QualityProfiles.Id` | Not supplied |
| `water_quality_readings` | `source_id` | `sources.source_id` | Not supplied |

“Not supplied” means that the available evidence did not establish whether the child FK column is nullable. It does not mean `NOT NULL`.

## 5. Confirmed optional relationships

The following six columns were confirmed nullable in the supplied Supabase nullability checks:

- `milp_model_output.origin_run_id` → `Runs.Id`
- `milp_model_output.scenario_db_id` → `Scenarios.Id`
- `milp_model_output.input_id` → `milp_model_input.id`
- `milp_ai_output.origin_run_id` → `Runs.Id`
- `Runs.ReusedMilpFromRunId` → `Runs.Id`
- `Runs.ReusedAiFromRunId` → `Runs.Id`

The two `Runs` self-references have separate meanings:

- `ReusedMilpFromRunId` identifies the earlier run that supplied the MILP result.
- `ReusedAiFromRunId` identifies the earlier run that supplied the AI result.

They must remain separate relationships. A generic `reused_by` label alone does not explain the two columns.

## 6. Run and model input/output relationships

The supplied constraints report relationships in both directions between `Runs` and the integration tables. The duplicate constraint names and differing referential actions are inventoried in Section 7; the logical relationships below are listed once:

- `milp_model_input.run_id` references `Runs.Id`.
- `Runs.MilpInputId` references `milp_model_input.id`.
- `milp_model_output.origin_run_id` references `Runs.Id`.
- `Runs.MilpOutputId` references `milp_model_output.id`.
- `milp_ai_output.origin_run_id` references `Runs.Id`.
- `Runs.AiOutputId` references `milp_ai_output.id`.

These are separate reported FK constraints. Do not remove or merge one side based only on the fact that the same pair of tables is connected in both directions.

The unique constraint on `milp_model_input.run_id` limits each run to at most one input row through that column.


## 7. Duplicate physical FK constraints – mentor review required

The supplied Supabase `pg_constraint` output reports repeated FK constraints for some of the logical relationships shown above. The ERD intentionally draws each logical relationship once; duplicate physical constraints do not create additional logical relationships.

### 7.1 Conflicting reported `ON DELETE` actions

| Child table | FK column | Parent column | Constraint names and reported actions |
|---|---|---|---|
| `Runs` | `AiOutputId` | `milp_ai_output.id` | `FK_Runs_milp_ai_output_AiOutputId` (`RESTRICT`); `fk_runs_ai_output` (`SET NULL`) |
| `Runs` | `MilpInputId` | `milp_model_input.id` | `FK_Runs_milp_model_input_MilpInputId` (`RESTRICT`); `fk_runs_milp_input` (`SET NULL`) |
| `Runs` | `MilpOutputId` | `milp_model_output.id` | `FK_Runs_milp_model_output_MilpOutputId` (`RESTRICT`); `fk_runs_milp_output` (`SET NULL`) |
| `Runs` | `ReusedAiFromRunId` | `Runs.Id` | `FK_Runs_Runs_ReusedAiFromRunId` (`RESTRICT`); `fk_runs_reused_ai_from_run` (`SET NULL`) |
| `Runs` | `ReusedMilpFromRunId` | `Runs.Id` | `FK_Runs_Runs_ReusedMilpFromRunId` (`RESTRICT`); `fk_runs_reused_milp_from_run` (`SET NULL`) |
| `milp_model_input` | `run_id` | `Runs.Id` | `FK_milp_model_input_Runs_run_id` (`RESTRICT`); `fk_milp_model_input_run` (`CASCADE`) |
| `milp_ai_output` | `origin_run_id` | `Runs.Id` | `FK_milp_ai_output_Runs_origin_run_id` (`RESTRICT`); `fk_milp_ai_output_origin_run` (`SET NULL`) |
| `milp_model_output` | `origin_run_id` | `Runs.Id` | `FK_milp_model_output_Runs_origin_run_id` (`RESTRICT`); `fk_milp_model_output_origin_run` (`SET NULL`) |

### 7.2 Repeated reported definitions with matching delete action

| Child table | FK column | Parent column | Constraint names | Reported action |
|---|---|---|---|---|
| `milp_ai_output` | `milp_output_id` | `milp_model_output.id` | `FK_milp_ai_output_milp_model_output_milp_output_id`; `fk_milp_ai_output_milp_output` | `RESTRICT` |
| `milp_ai_output` | `scenario_id` | `Scenarios.Id` | `FK_milp_ai_output_Scenarios_scenario_id`; `fk_milp_ai_output_scenario` | `RESTRICT` |
| `milp_model_input` | `scenario_id` | `Scenarios.Id` | `FK_milp_model_input_Scenarios_scenario_id`; `fk_milp_model_input_scenario` | `RESTRICT` |
| `milp_model_output` | `input_id` | `milp_model_input.id` | `FK_milp_model_output_milp_model_input_input_id`; `fk_milp_model_output_input` | `RESTRICT` |
| `milp_model_output` | `scenario_db_id` | `Scenarios.Id` | `FK_milp_model_output_Scenarios_scenario_db_id`; `fk_milp_model_output_scenario` | `RESTRICT` |

The output shows matching `ON DELETE` actions for these five pairs. Confirm the complete live definitions (including `ON UPDATE`, match type and validation state) before classifying them as identical constraints.

### 7.3 ERD treatment

- Keep one ERD relationship for each logical FK column relationship.
- Do not remove, merge or alter physical constraints as part of Task 26 documentation.
- The supplied output reports conflicting referential actions for the eight relationships in Section 7.1. They cannot be represented by one unambiguous action until the mentor/database owner decides the intended behavior.
- The repeated definitions in Section 7.2 should be recorded for review, not drawn as duplicate relationship lines.
- Check Entity Framework models and migration history alongside the live catalog before any approved database cleanup.
- The supplied constraint output does not provide nullability. Keep the six previously confirmed nullable columns optional and do not infer the other columns are mandatory.

## 8. Primary keys and unique constraints relevant to this ERD

| Table | Primary key | Additional unique constraint |
|---|---|---|
| `Scenarios` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `Runs` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `OptimisationResults` | `Id` | `RunId` (reported in application relationship documentation) |
| `milp_model_input` | `id` | `run_id` |
| `milp_model_output` | `id` | None reported in supplied inventory |
| `milp_ai_output` | `id` | None reported in supplied inventory |
| `WaterSources` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `Plants` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `DemandZones` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `SourcePlantLinks` | `Id` | `ExternalId`; (`SourceId`, `PlantId`) |
| `PlantZoneLinks` | `Id` | `ExternalId`; (`PlantId`, `ZoneId`) |
| `QualityProfiles` | `Id` | `ExternalId` (reported in application relationship documentation) |
| `QualityParameters` | `Id` | None reported in supplied inventory |
| `sources` | `source_id` | None reported in supplied inventory |
| `water_quality_readings` | `record_id` | None reported in supplied inventory |
| `Final_Data` | `record_id` | `unique_source_measurement` on (`source_id`, `measurement_datetime`) |

The supplied Supabase output reports the `Final_Data.record_id` primary-key constraint name as `sources_pkey`. The separate `sources` table has `source_id` as its primary key. These are different tables; the constraint name does not create a relationship between them. Confirm constraint ownership with the catalog query in the Task 28 document.

## 9. `Final_Data` is a separate monitoring dataset

The supplied `Final_Data` schema is:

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

The supplied unique constraint is `unique_source_measurement` on (`source_id`, `measurement_datetime`). No FK was reported from `Final_Data.source_id` to `sources.source_id` or `WaterSources.Id`, so no such relationship is drawn.

The data profile previously supplied for this table contained 32,339 records and referred to 46 monitoring locations. This wording should not be changed to “46 distinct water sources”; three sources were described as configured for MILP.

The data-quality profile reported 664 rows with `ph = 0`. These rows are non-NULL values in a null-count query, but they require a separate quality check. They must not automatically be treated as missing or as valid measurements.

## 10. Timestamp and unit notes

`Final_Data.measurement_datetime` is stored as `text`, while `created_at` is `timestamptz`. These are different representations. Do not treat them as interchangeable. Any conversion of `measurement_datetime` requires validation of the stored text formats and timezone assumptions.

The following business definitions or units still require confirmation from the data owner:

- `capacity_ml`: exact unit and business definition.
- `cost_per_ml`: currency and calculation basis.
- `alkalinity`: unit and measurement method.
- `turbidity`: unit and measurement method.
- `colour`: scale and unit.
- `temperature`: unit and measurement method.

## 11. Verification items before database sign-off

Before describing this ERD as fully verified against the live database:

1. Run the Task 28 FK nullability query and update all “Not supplied” values.
2. Confirm the owner and definition of the `sources_pkey` constraint.
3. Obtain mentor/database-owner review of the duplicate FK inventory in Section 7; do not drop or alter constraints without approval.
4. Resolve or explicitly accept the eight conflicting `ON DELETE` action pairs listed in Section 7.1.
5. Confirm the complete definitions of the five repeated FK pairs in Section 7.2, including `ON UPDATE`, match type and validation state.
6. Compare the live Supabase relationships with the current Entity Framework models and migrations.
7. Confirm the units and business definitions listed in Section 10 with the data owner.

## 12. Repository location

Save this file as:

`Data_sci_scripts/docs/schema/erd.md`

Keep it alongside `data_dictionary.md` and `table_relationships.md`, and link it from `Data_sci_scripts/Documentation.md`.
