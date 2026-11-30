# Aqua Blend – Database Tables, Keys and Relationships

## 1. Purpose and scope

This document records the primary keys, foreign keys and unique constraints visible in the supplied Supabase `public` schema constraint query.

It distinguishes database-enforced relationships from conceptual relationships. A matching column name or apparent business association is not sufficient to establish a foreign key.

The supplied query returned duplicate constraint-name variants for several application relationships. Logical column relationships are listed once below. Review the live database and migration history before making schema changes.

## 2. Primary keys

| Table | Primary key |
|---|---|
| `DemandZones` | `Id` |
| `Final_Data` | `record_id` |
| `Final_Data_Backup_20260803` | `record_id` |
| `Final_Data_Backup_20260827` | `record_id` |
| `Final_Data_duplicate` | `record_id` |
| `OptimisationResults` | `Id` |
| `PlantZoneLinks` | `Id` |
| `Plants` | `Id` |
| `QualityParameters` | `Id` |
| `QualityProfiles` | `Id` |
| `Runs` | `Id` |
| `Scenarios` | `Id` |
| `SourcePlantLinks` | `Id` |
| `WaterSources` | `Id` |
| `WMIS_Batch2` | `id` |
| `__EFMigrationsHistory` | `MigrationId` |
| `milp_ai_output` | `id` |
| `milp_model_input` | `id` |
| `milp_model_output` | `id` |
| `sources` | `source_id` |
| `water_quality_readings` | `record_id` |

No primary key was listed in the supplied result for `Final_Data_Processed`, `Final_Data_Backup_20260725`, `final_data_staging` or `final_data_staging_duplicate`. This records the query output only; it does not establish whether those tables are intended to have keys.

## 3. Foreign-key relationships

| Child table | Foreign-key column | Referenced table | Referenced column |
|---|---|---|---|
| `OptimisationResults` | `ScenarioId` | `Scenarios` | `Id` |
| `OptimisationResults` | `RunId` | `Runs` | `Id` |
| `PlantZoneLinks` | `PlantId` | `Plants` | `Id` |
| `PlantZoneLinks` | `ZoneId` | `DemandZones` | `Id` |
| `QualityParameters` | `QualityProfileId` | `QualityProfiles` | `Id` |
| `Runs` | `ScenarioId` | `Scenarios` | `Id` |
| `Runs` | `ReusedMilpFromRunId` | `Runs` | `Id` |
| `Runs` | `ReusedAiFromRunId` | `Runs` | `Id` |
| `Runs` | `MilpInputId` | `milp_model_input` | `id` |
| `Runs` | `MilpOutputId` | `milp_model_output` | `id` |
| `Runs` | `AiOutputId` | `milp_ai_output` | `id` |
| `SourcePlantLinks` | `SourceId` | `WaterSources` | `Id` |
| `SourcePlantLinks` | `PlantId` | `Plants` | `Id` |
| `milp_ai_output` | `scenario_id` | `Scenarios` | `Id` |
| `milp_ai_output` | `origin_run_id` | `Runs` | `Id` |
| `milp_ai_output` | `milp_output_id` | `milp_model_output` | `id` |
| `milp_model_input` | `run_id` | `Runs` | `Id` |
| `milp_model_input` | `scenario_id` | `Scenarios` | `Id` |
| `milp_model_output` | `origin_run_id` | `Runs` | `Id` |
| `milp_model_output` | `scenario_db_id` | `Scenarios` | `Id` |
| `milp_model_output` | `input_id` | `milp_model_input` | `id` |
| `water_quality_readings` | `source_id` | `sources` | `source_id` |

### Relationship interpretation

- `Scenarios` is referenced by `Runs`, `OptimisationResults`, `milp_model_input`, `milp_model_output` and `milp_ai_output`.
- `Runs` is referenced by `OptimisationResults`, model input/output and AI output records. It also has self-referencing foreign keys for reused MILP and AI runs.
- `PlantZoneLinks` links `Plants` with `DemandZones`.
- `SourcePlantLinks` links `WaterSources` with `Plants`.
- `QualityParameters` references `QualityProfiles`.
- `milp_model_output` references `milp_model_input`.
- `milp_ai_output` references `milp_model_output`.
- `water_quality_readings` references `sources`.

## 4. Unique constraints

| Table | Constraint name | Columns |
|---|---|---|
| `Final_Data` | `unique_source_measurement` | (`source_id`, `measurement_datetime`) |
| `Final_Data_Backup_20260803` | `Final_Data_Backup_20260803_source_id_measurement_datetime_key` | (`source_id`, `measurement_datetime`) |
| `Final_Data_Backup_20260827` | `Final_Data_Backup_20260827_source_id_measurement_datetime_key` | (`source_id`, `measurement_datetime`) |
| `Final_Data_duplicate` | `Final_Data_duplicate_source_id_measurement_datetime_key` | (`source_id`, `measurement_datetime`) |
| `milp_model_input` | `milp_model_input_run_id_key` | (`run_id`) |
| `final_data_staging` | `final_data_staging_source_datetime_unique` | (`source_id`, `measurement_datetime`) |
| `final_data_staging_duplicate` | `final_data_staging_duplicate_source_id_measurement_datetime_key` | (`source_id`, `measurement_datetime`) |

Primary keys are inherently unique and are listed separately above.

## 5. ER diagram

The diagram below represents the logical foreign-key relationships reported by the supplied constraint query.

```mermaid
erDiagram
    Scenarios ||--o{ Runs : has
    Scenarios ||--o{ OptimisationResults : has
    Runs ||--o{ OptimisationResults : associated_with
    Runs ||--o| milp_model_input : has_input
    Scenarios ||--o{ milp_model_input : scopes
    Runs ||--o{ milp_model_output : produces
    Scenarios ||--o{ milp_model_output : scopes
    milp_model_input ||--o{ milp_model_output : informs
    Runs ||--o{ milp_ai_output : produces
    Scenarios ||--o{ milp_ai_output : scopes
    milp_model_output ||--o{ milp_ai_output : informs
    QualityProfiles ||--o{ QualityParameters : contains
    Plants ||--o{ PlantZoneLinks : linked_to
    DemandZones ||--o{ PlantZoneLinks : linked_to
    WaterSources ||--o{ SourcePlantLinks : linked_to
    Plants ||--o{ SourcePlantLinks : linked_to
    Runs ||--o{ Runs : reused_by
    sources ||--o{ water_quality_readings : has_readings
```

The diagram shows logical FK navigation. The unique constraint on `milp_model_input.run_id` limits each run to at most one input row through that column. The supplied constraint query did not include delete/update actions, so the diagram does not assert cascade or restrict behaviour.

## 6. `Final_Data` relationship status

`Final_Data` has:
- Primary key: `record_id`.
- Unique constraint: (`source_id`, `measurement_datetime`).
- No foreign key reported in the supplied constraint output.

Although `Final_Data` contains a `source_id` column, the supplied metadata does not show a foreign key to `WaterSources.Id` or `sources.source_id`. Do not draw or describe either relationship as database-enforced without further evidence.

The table `water_quality_readings` does have a foreign key from `source_id` to `sources.source_id`. This is a separate relationship and should not be conflated with `Final_Data`.

## 7. Notes and verification items

1. The supplied constraint output contains multiple differently named foreign-key constraints for some of the same `Runs`, `milp_model_input`, `milp_model_output` and `milp_ai_output` column relationships. The table above lists each logical column relationship once. Inspect `pg_constraint` and migration history to determine whether multiple physical constraints exist and whether they are intentional.
2. The constraint query did not include `ON DELETE` or `ON UPDATE` actions. No cascade or restrict behaviour is asserted here.
3. Backup, duplicate, processed and staging tables are listed where relevant to keys and uniqueness, but they are not assumed to be part of the active application data model.
4. Confirm whether the absence of primary keys on `Final_Data_Processed`, `Final_Data_Backup_20260725` and staging tables is intentional.
5. Compare this live database inventory with the repository's Entity Framework models and migration files before changing the schema. The application model and water-quality dataset are related project assets, but they are not interchangeable schemas.

## 8. Source and limitations

This document is based on the Supabase table-constraint query results supplied for the project. It records reported primary keys, foreign keys and unique constraints. It does not infer additional relationships from column names, and it does not include unprovided column definitions, indexes, check constraints, triggers, policies or referential actions.
