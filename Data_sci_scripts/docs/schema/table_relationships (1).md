# Aqua Blend – Database Tables, Keys and Relationships

## 1. Purpose and scope

This document records the primary keys, foreign keys, unique constraints and logical relationships visible in the supplied Supabase `public` schema constraint results, together with the additional nullability checks supplied for selected foreign-key columns.

It distinguishes database-enforced relationships from conceptual relationships. A matching column name or apparent business association is not sufficient to establish a foreign key.

The supplied constraint query returned duplicate constraint-name variants for several application relationships. Logical column relationships are listed once below. Review the live database and migration history before making schema changes.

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

### `Final_Data` primary-key constraint name

The supplied Supabase constraint results report `record_id` as the primary-key column of `public."Final_Data"` under the constraint name `sources_pkey`. The separate `public.sources` table has `source_id` as its primary key. These are separate tables and separate primary-key definitions. The constraint name alone must not be used to infer a relationship between them.

The constraint name is documented as returned by the supplied query. Independently confirm it against `pg_constraint` together with the owning relation/table name if the naming remains in question.

## 3. Foreign-key relationships

| Child table | Foreign-key column | Referenced table | Referenced column | Child FK nullable? |
|---|---|---|---|---|
| `OptimisationResults` | `ScenarioId` | `Scenarios` | `Id` | Not supplied |
| `OptimisationResults` | `RunId` | `Runs` | `Id` | Not supplied |
| `PlantZoneLinks` | `PlantId` | `Plants` | `Id` | Not supplied |
| `PlantZoneLinks` | `ZoneId` | `DemandZones` | `Id` | Not supplied |
| `QualityParameters` | `QualityProfileId` | `QualityProfiles` | `Id` | Not supplied |
| `Runs` | `ScenarioId` | `Scenarios` | `Id` | Not supplied |
| `Runs` | `ReusedMilpFromRunId` | `Runs` | `Id` | Yes |
| `Runs` | `ReusedAiFromRunId` | `Runs` | `Id` | Yes |
| `Runs` | `MilpInputId` | `milp_model_input` | `id` | Not supplied |
| `Runs` | `MilpOutputId` | `milp_model_output` | `id` | Not supplied |
| `Runs` | `AiOutputId` | `milp_ai_output` | `id` | Not supplied |
| `SourcePlantLinks` | `SourceId` | `WaterSources` | `Id` | Not supplied |
| `SourcePlantLinks` | `PlantId` | `Plants` | `Id` | Not supplied |
| `milp_ai_output` | `scenario_id` | `Scenarios` | `Id` | Not supplied |
| `milp_ai_output` | `origin_run_id` | `Runs` | `Id` | Yes |
| `milp_ai_output` | `milp_output_id` | `milp_model_output` | `id` | Not supplied |
| `milp_model_input` | `run_id` | `Runs` | `Id` | Not supplied |
| `milp_model_input` | `scenario_id` | `Scenarios` | `Id` | Not supplied |
| `milp_model_output` | `origin_run_id` | `Runs` | `Id` | Yes |
| `milp_model_output` | `scenario_db_id` | `Scenarios` | `Id` | Yes |
| `milp_model_output` | `input_id` | `milp_model_input` | `id` | Yes |
| `water_quality_readings` | `source_id` | `sources` | `source_id` | Not supplied |

“Not supplied” means the nullability result was not included in the evidence used for this document; it does not mean the column is non-nullable.

### Optional foreign-key relationships confirmed by the supplied nullability checks

The following foreign-key columns are nullable, so the corresponding child record may exist without a referenced parent row:

- `milp_model_output.origin_run_id` → `Runs.Id`
- `milp_model_output.scenario_db_id` → `Scenarios.Id`
- `milp_model_output.input_id` → `milp_model_input.id`
- `milp_ai_output.origin_run_id` → `Runs.Id`
- `Runs.ReusedMilpFromRunId` → `Runs.Id`
- `Runs.ReusedAiFromRunId` → `Runs.Id`

The two nullable self-references in `Runs` are distinct:
- `ReusedMilpFromRunId` identifies the earlier run that supplied the MILP result.
- `ReusedAiFromRunId` identifies the earlier run that supplied the AI result.

They are shown separately in the ER diagram and must not be combined into one generic reused-run relationship.

## 4. Relationship interpretation

- `Scenarios` is referenced by `Runs`, `OptimisationResults`, `milp_model_input`, `milp_model_output` and `milp_ai_output`.
- `Runs` is referenced by `OptimisationResults`, model input/output and AI output records. It also has two distinct nullable self-references for reused MILP and AI runs.
- `PlantZoneLinks` links `Plants` with `DemandZones`.
- `SourcePlantLinks` links `WaterSources` with `Plants`.
- `QualityParameters` references `QualityProfiles`.
- `milp_model_output` references `milp_model_input` through the nullable `input_id` column.
- `milp_ai_output` references `milp_model_output`.
- `water_quality_readings` references `sources`.

## 5. Unique constraints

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

## 6. ER diagram

The diagram below represents the logical foreign-key relationships reported by the supplied constraint query. Optionality is shown for the nullable columns confirmed by the supplied Supabase nullability checks. Nullability for other foreign-key columns was not supplied here and should be verified before treating those relationships as mandatory.

```mermaid
erDiagram
    Scenarios ||--o{ Runs : has
    Scenarios ||--o{ OptimisationResults : has
    Runs ||--o{ OptimisationResults : associated_with
    Runs ||--o| milp_model_input : has_input
    Scenarios ||--o{ milp_model_input : scopes
    Runs o|--o{ milp_model_output : origin_run
    Scenarios o|--o{ milp_model_output : scenario
    milp_model_input o|--o{ milp_model_output : input
    Runs o|--o{ milp_ai_output : origin_run
    Scenarios ||--o{ milp_ai_output : scopes
    milp_model_output ||--o{ milp_ai_output : informs
    QualityProfiles ||--o{ QualityParameters : contains
    Plants ||--o{ PlantZoneLinks : linked_to
    DemandZones ||--o{ PlantZoneLinks : linked_to
    WaterSources ||--o{ SourcePlantLinks : linked_to
    Plants ||--o{ SourcePlantLinks : linked_to
    Runs o|--o{ Runs : reused_milp_from
    Runs o|--o{ Runs : reused_ai_from
    sources ||--o{ water_quality_readings : has_readings
```

### Notes below the diagram

The `reused_by` arrow used in earlier versions of the diagram covers both self-reference links listed separately in Section 3. They are represented here as two distinct arrows:

- `ReusedMilpFromRunId` identifies the earlier run that supplied the MILP result.
- `ReusedAiFromRunId` identifies the earlier run that supplied the AI result.

Both columns are nullable, so either reused-run relationship may be absent.

The unique constraint on `milp_model_input.run_id` limits each run to at most one input row through that column. The supplied constraint query did not include delete/update actions, so the diagram does not assert cascade or restrict behaviour.

## 7. `Final_Data` relationship status

`Final_Data` has:
- Primary key column: `record_id` (constraint name reported as `sources_pkey`).
- Unique constraint: (`source_id`, `measurement_datetime`).
- No foreign key reported in the supplied constraint output.

Although `Final_Data` contains a `source_id` column, the supplied metadata does not show a foreign key to `WaterSources.Id` or `sources.source_id`. Do not draw or describe either relationship as database-enforced without further evidence.

The table `water_quality_readings` does have a foreign key from `source_id` to `sources.source_id`. This is a separate relationship and should not be conflated with `Final_Data`.

## 8. Notes and verification items

1. The supplied constraint output contains multiple differently named foreign-key constraints for some of the same `Runs`, `milp_model_input`, `milp_model_output` and `milp_ai_output` column relationships. The table above lists each logical column relationship once. Inspect `pg_constraint` and migration history to determine whether multiple physical constraints exist and whether they are intentional.
2. The constraint query did not include `ON DELETE` or `ON UPDATE` actions. No cascade or restrict behaviour is asserted here.
3. Backup, duplicate, processed and staging tables are listed where relevant to keys and uniqueness, but they are not assumed to be part of the active application data model.
4. Confirm whether the absence of primary keys on `Final_Data_Processed`, `Final_Data_Backup_20260725` and staging tables is intentional.
5. Compare this live database inventory with the repository's Entity Framework models and migration files before changing the schema.
6. Nullability was explicitly supplied for the six optional FK columns identified in Section 3. Nullability for the remaining foreign-key columns was not included in the supplied evidence and is therefore marked “Not supplied” in the table.

## 9. Suggested documentation location

Keep the two schema documents together at:

- `Data_sci_scripts/docs/schema/data_dictionary.md`
- `Data_sci_scripts/docs/schema/table_relationships.md`

Add links from `Data_sci_scripts/Documentation.md` so contributors can find the current schema documentation and later add the final Sprint 2 ERD in the same folder. Suggested Markdown links:

```markdown
## Database schema documentation

- [Final_Data data dictionary](docs/schema/data_dictionary.md)
- [Database tables and relationships](docs/schema/table_relationships.md)
- [Final ERD](docs/schema/erd.md) (to be added in Sprint 2)
```

## 10. Source and limitations

This document is based on the Supabase table-constraint query results supplied for the project and the additional Supabase FK nullability results described in the review comments. It records reported primary keys, foreign keys, selected nullability and unique constraints. It does not infer additional relationships from column names, and it does not include unprovided column definitions, indexes, check constraints, triggers, policies or referential actions.

The `sources_pkey` constraint-name attribution is recorded as it appeared in the supplied constraint results. Independently confirm it against the live catalog if the naming remains in question.
