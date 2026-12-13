# AquaBlend `ScenarioData` Contract Guide

## 1. Purpose

[`src/contracts/scenario_data.py`](../src/contracts/scenario_data.py) defines the data structures passed from data loading to preprocessing.

```text
Scenario JSON + Supabase or inline source rows
          |
          v
    data_loader.py
 loads, normalises and validates
          |
          v
      ScenarioData
 shared scenario input contract
          |
          v
    preprocessing.py
 transforms raw inputs into
      ModelParameters
          |
          v
     model.py
```

`ScenarioData` is the boundary between external data sources and the mathematical model.

The contract is kept separate from [`data_loader.py`](../src/data_loader.py) so that:

- the loader, preprocessing and tests import one shared definition;
- database-specific names are converted to contract names before data enters the contract;
- source quality is a dictionary keyed by parameter id, so a new parameter needs no new field;
- tests can build `ScenarioData` directly, without Supabase;
- source readiness, origin and provenance stay available for auditing.


---

## 2. Contents and classes

The contract contains scenario identity and metadata; source availability bounds, costs and quality values; plant capacity bounds, costs, removal processes and inlet limits; demand-zone requirements; directed source-to-plant and plant-to-zone links; quality-limit definitions; loader validation issues; and readiness and provenance metadata.

It does not contain database credentials, SQL or connection objects, raw database rows, scenario file paths, decision variables, objective terms, constraints, solver configuration or output, optimised flows or decisions, transformed (model-unit) quality values, or chemical dosing and batching configuration (not implemented yet).

| Class | Represents | Main downstream use |
|---|---|---|
| `SourceInput` | One water source | Source set, withdrawal bounds, source costs and quality values |
| `PlantInput` | One treatment plant | Plant set, activation costs, throughput bounds, removal processes and inlet limits |
| `RemovalProcessInput` | One removal process at a plant | Process order \(\mathcal{R}_t\) and fixed cost \(F_{tr}\) |
| `RemovalEffectInput` | How one process acts on one quality parameter | \(H_{trp}\) and \(C_{trp}\) |
| `InletLimitInput` | A plant's inlet limits for one quality parameter | \(\underline{I}_{tp}, \overline{I}_{tp}\) |
| `DemandZoneInput` | One delivery zone | Zone set and demand parameter |
| `SourcePlantLinkInput` | One source-to-plant arc | Network topology and source-to-plant link capacity |
| `PlantZoneLinkInput` | One plant-to-zone arc | Network topology and plant-to-zone link capacity |
| `ScenarioData` | One complete scenario | Sole structured input to preprocessing |

---

## 3. Conventions

### 3.1 Dataclasses

Every public class uses `@dataclass(frozen=True, slots=True)`.

| Option | Meaning | Reason |
|---|---|---|
| `frozen=True` | Fields cannot be reassigned after construction. | Protects validated input from accidental mutation between pipeline stages. |
| `slots=True` | Only declared attributes may exist. | Prevents accidental fields and reduces per-instance memory. |
| Type annotations | Every field declares an expected type. | Supports code review, editor assistance and static analysis. |
| Tuples for collections | Scenario collections are immutable at the top level. | Preserves ordering while discouraging downstream modification. |

`frozen=True` is not a deep freeze. The `quality`, `quality_limits` and `provenance` dictionaries should therefore be treated as read-only after construction.

### 3.2 Units in names

Scalar quantities carry their unit in the field name, e.g. `maximum_withdrawal_ml_per_day` and `cost_per_ml`. Quality values have their units defined in `quality_limits["parameters"][parameter_id]["unit"]`.

### 3.3 Where validation is documented

- [`docs/data_loader.md`](data_loader.md) [§5](data_loader.md#5-validation-rules) (checks on each input value: configuration and database, number and boolean parsing, sources, plants, demand zones, network links, quality-limit definitions) and [§6](data_loader.md#6-error-behaviour) (which problems stop the load and which become validation issues).
- [`docs/preprocessing.md`](preprocessing.md) [§4](preprocessing.md#4-formal-contract-invariants) (invariants of `ModelParameters`: id, arc and quality coverage, numeric validity), [§5](preprocessing.md#5-ph-transformation)–[§6](preprocessing.md#6-other-quality-transformations) (pH and other quality transformations), [§7](preprocessing.md#7-entity-and-arc-filtering) (which sources, plants and links are dropped), [§8](preprocessing.md#8-pre-solver-checks) (capacity and quality feasibility checks, structural warnings) and [§12](preprocessing.md#12-error-behaviour) (error behaviour).
- [`json_contracts/model_input_specification.md`](../json_contracts/model_input_specification.md) [§3](../json_contracts/model_input_specification.md#3-field-specification) (the rule for each JSON input field; [§3.7](../json_contracts/model_input_specification.md#37-quality_limits--p-in-mathcalp) for `quality_limits`).
- Who validates what: [`data_loader.md` §7](data_loader.md#7-responsibility-boundary) and [`preprocessing.md` §10](preprocessing.md#10-responsibility-boundaries).

---

## 4. `SourceInput`

### 4.1 Purpose

`SourceInput` represents one water source that may supply the network. The loader converts database-specific names into contract names, for example:

```text
database: max_available_ml_per_day
contract: maximum_withdrawal_ml_per_day
```

### 4.2 Quality keys

Source quality values are stored as `quality: dict[str, float]`. Each parameter definition in `quality_limits["parameters"]` has an `id`, used as the key by the loader, preprocessing and model, and a display `name`. The full field rules are in [`json_contracts/model_input_specification.md` §3.7](../json_contracts/model_input_specification.md#37-quality_limits--p-in-mathcalp).

For a strict, formulation-ready scenario, every usable source must satisfy:

```python
set(source.quality) == set(scenario.quality_limits["parameters"])
```

Keys must match exactly, including case (`ph` and `pH` are different keys). The check fails immediately when a source value is missing, a source has an unknown parameter, a limit has no matching source value, or different names (such as `alkalinity_mg_l_caco3` and `alkalinity`) are used on the two sides.

Values are loaded from the configured Supabase view or from inline source rows, using each parameter's `source_field`. The scenario `sources` array is only a selection list and does not repeat the measurements.

### 4.3 Field reference

| Field | Type | Purpose | Typical origin | Downstream use | Validation notes |
|---|---|---|---|---|---|
| `source_id` | `str` | Stable unique source identifier. | Database and scenario JSON | Builds source set \(S\); keys source parameters and variables | Required and unique within a scenario. |
| `name` | `str` | Human-readable source name. | Database | Logs, warnings and reports | Display only; relationships use `source_id`. |
| `source_type` | `str` | Physical source category such as reservoir or river. | Database | Reporting and possible future source-specific rules | Informational in the current formulation. |
| `enabled` | `bool` | Indicates whether the source is enabled in scenario configuration. | Scenario JSON | Scenario filtering and diagnostics | Disabled sources should be filtered consistently before model construction. |
| `forced_inactive` | `bool` | Explicitly excludes an otherwise available source. | Scenario JSON | Preprocessing omits the source and its outgoing arcs | Useful for outage and what-if scenarios. |
| `minimum_withdrawal_ml_per_day` | `float \| None` | Minimum daily withdrawal when the source is active. | Database or scenario override | Becomes `source_min_withdrawal[source_id]` | Must be finite, non-negative and no greater than the maximum. |
| `maximum_withdrawal_ml_per_day` | `float \| None` | Maximum daily withdrawal. | Database or scenario override | Becomes `source_max_withdrawal[source_id]` | Must be finite, non-negative and at least the minimum. |
| `withdrawal_bounds_origin` | `str` | Records whether effective bounds came from the database, scenario overrides or both. | Derived by loader | Auditability and warnings | Values are `database`, `inline`, `scenario_override` or `mixed`. |
| `fixed_activation_cost` | `float` | Cost incurred when the source is activated. | Scenario configuration | Becomes `source_fixed_cost[source_id]` | Must be finite and non-negative. |
| `cost_per_ml` | `float \| None` | Variable cost per ML withdrawn. | Database | Becomes `source_unit_cost[source_id]` | Required for usable sources and must be non-negative. |
| `quality` | `dict[str, float]` | Raw representative source-quality values keyed by canonical parameter identifier. | Database quality view, normalised by loader | Preprocessing transforms and writes `source_quality[(source_id, parameter_id)]` | Keys must match `quality_limits["parameters"]`. Values must be finite and valid for each parameter. |
| `has_estimated_values` | `bool` | Indicates that at least one relevant input is estimated or overridden. | Derived by loader | Policy enforcement and warnings | Scenario overrides may count as estimated/overridden values. |
| `database_model_ready` | `bool` | Database-view readiness before scenario-level overrides. | Database view | Warnings and audit information | Does not independently determine `ScenarioData.is_ready`. |
| `availability_status` | `str` | Descriptive database readiness status. | Database view | Diagnostics and reporting | Informational in the current model. |
| `provenance` | `dict[str, str \| None]` | Records where selected source values came from. | Database provenance columns | Audit and debugging | Contract does not enforce a fixed provenance-key set. |

### 4.4 Formulation mapping

| `SourceInput` field | Preprocessing output | Formulation role |
|---|---|---|
| `source_id` | `source_ids` | Source set \(S\) |
| `minimum_withdrawal_ml_per_day` | `source_min_withdrawal` | \(\underline{W}_s\) |
| `maximum_withdrawal_ml_per_day` | `source_max_withdrawal` | \(\overline{W}_s\) |
| `fixed_activation_cost` | `source_fixed_cost` | \(F_s\) |
| `cost_per_ml` | `source_unit_cost` | \(C_s\) |
| `quality[parameter_id]` | `source_quality[(source_id, parameter_id)]` | \(Q_{sp}\) |

### 4.5 Example

```python
SourceInput(
    source_id="225103",
    name="Thomson Reservoir",
    source_type="reservoir",
    enabled=True,
    forced_inactive=False,
    minimum_withdrawal_ml_per_day=100.0,
    maximum_withdrawal_ml_per_day=700.0,
    withdrawal_bounds_origin="scenario_override",
    fixed_activation_cost=0.0,
    cost_per_ml=1.25,
    quality={
        "ph": 7.2,
        "alkalinity": 45.0,
        "turbidity": 1.1,
    },
    has_estimated_values=True,
    database_model_ready=False,
    availability_status="withdrawal_bounds_required",
    provenance={
        "minimum_withdrawal": None,
        "maximum_withdrawal": None,
        "cost": "source-cost dataset",
    },
)
```

---

## 5. `PlantInput`

### 5.1 Purpose

`PlantInput` represents one treatment plant. It provides the data needed to create the plant set, plant activation decisions, throughput bounds and cost terms.

### 5.2 Field reference

| Field | Type | Purpose | Downstream use | Validation notes |
|---|---|---|---|---|
| `plant_id` | `str` | Stable unique plant identifier. | Builds plant set \(T\); keys plant parameters and arcs | Required and unique. |
| `name` | `str` | Human-readable plant name. | Logs and reports | Display only. |
| `enabled` | `bool` | Indicates whether the plant is enabled. | Scenario topology selection | Disabled plants should be filtered consistently. |
| `minimum_processing_capacity_ml_per_day` | `float` | Minimum throughput when the plant is active. | `plant_min_throughput[plant_id]` | Must be finite, non-negative and no greater than maximum. |
| `maximum_processing_capacity_ml_per_day` | `float \| None` | Maximum daily processing capacity. | `plant_max_throughput[plant_id]` | Required for preprocessing and must be at least the minimum. |
| `fixed_activation_cost` | `float` | Cost incurred when the plant is activated. | `plant_fixed_cost[plant_id]` | Must be finite and non-negative. |
| `treatment_cost_per_ml` | `float` | Variable treatment cost per ML processed. | `plant_unit_treatment_cost[plant_id]` | Must be finite and non-negative. |
| `removal_processes` | `tuple[RemovalProcessInput, ...]` | Enabled removal processes in flow order \(\mathcal{R}_t\), each with its fixed cost \(F_{tr}\) and per-parameter `acts_on` effects \(H_{trp}\), \(C_{trp}\). | `removal_*` fields | Optional, default `()`. Not validated yet. |
| `inlet_limits` | `dict[str, InletLimitInput]` | Inlet limits \(\underline{I}_{tp}, \overline{I}_{tp}\) keyed by raw quality parameter id, in raw units. | `inlet_quality_lb`, `inlet_quality_ub` | Optional, default `{}`. A missing parameter has no plant-specific limit. |

### 5.3 Formulation mapping

| `PlantInput` field | Preprocessing output | Formulation role |
|---|---|---|
| `plant_id` | `plant_ids` | Plant set \(T\) |
| `minimum_processing_capacity_ml_per_day` | `plant_min_throughput` | \(\underline{V}_t\) |
| `maximum_processing_capacity_ml_per_day` | `plant_max_throughput` | \(\overline{V}_t\) |
| `fixed_activation_cost` | `plant_fixed_cost` | \(F_t\) |
| `treatment_cost_per_ml` | `plant_unit_treatment_cost` | \(C_t\) |
| `removal_processes` (list order) | `removal_processes_by_plant`, `removal_process_order`, `removal_stage_index`, `removal_stage_count` | \(\mathcal{R}_t\), \(\mathcal{R}_{tp}\), stage \(i\), \(n_{tp}\) |
| `removal_processes[].fixed_cost_per_day`, `.acts_on` | `removal_fixed_cost`, `removal_max_fraction`, `removal_unit_cost` | \(F_{tr}\), \(H_{trp}\), \(C_{trp}\) |
| `inlet_limits` | `inlet_quality_lb`, `inlet_quality_ub` | \(\underline{I}_{tp}, \overline{I}_{tp}\); neutral bounds when a parameter is missing |

### 5.4 Example

```python
PlantInput(
    plant_id="plant_1",
    name="Toy Treatment Plant",
    enabled=True,
    minimum_processing_capacity_ml_per_day=100.0,
    maximum_processing_capacity_ml_per_day=1680.0,
    fixed_activation_cost=250.0,
    treatment_cost_per_ml=0.10,
    removal_processes=(
        RemovalProcessInput(
            process_id="sedimentation",
            fixed_cost_per_day=100.0,
            acts_on={"turbidity": RemovalEffectInput(max_removal_fraction=0.5, unit_cost=0.1)},
        ),
        RemovalProcessInput(
            process_id="filtration",
            fixed_cost_per_day=150.0,
            acts_on={"turbidity": RemovalEffectInput(max_removal_fraction=0.6, unit_cost=0.2)},
        ),
    ),
    inlet_limits={
        "turbidity": InletLimitInput(minimum=0.0, maximum=12.0)
    },
)
```

---

## 6. `DemandZoneInput`

`DemandZoneInput` represents one delivery zone with a required daily demand. The model requires the total flow delivered to each zone to be at least `demand_ml_per_day`.

| Field | Type | Purpose | Downstream use | Validation notes |
|---|---|---|---|---|
| `zone_id` | `str` | Stable unique zone identifier. | Builds zone set \(Z\); keys demand and delivery arcs | Required and unique. |
| `name` | `str` | Human-readable zone name. | Logs and reporting | Display only. |
| `demand_ml_per_day` | `float \| None` | Required daily delivery. | Becomes `demand_by_zone[zone_id]`, corresponding to \(D_z\) | Must be finite and non-negative in a strict scenario. |

Because unmet demand is not supported, a `demand_must_be_met` flag would always be `True`, so it is deliberately not in the contract.

---

## 7. Link classes

`SourcePlantLinkInput` is one directed connection from a source to a plant; `PlantZoneLinkInput` is one from a plant to a demand zone. They have the same fields apart from their two endpoints.

### 7.1 Field reference

| Field | Type | Purpose | Downstream use | Validation notes |
|---|---|---|---|---|
| `source_id`, `plant_id` (`SourcePlantLinkInput`) | `str` | Start and end of a source-to-plant arc. | Arc key `(source_id, plant_id)` | Must reference an available source and an existing plant. |
| `plant_id`, `zone_id` (`PlantZoneLinkInput`) | `str` | Start and end of a plant-to-zone arc. | Arc key `(plant_id, zone_id)` | Must reference an existing plant and an existing zone. |
| `enabled` | `bool` | Indicates whether the route is enabled. | Topology filtering | Disabled arcs should not enter model arc sets. |
| `maximum_flow_ml_per_day` | `float \| None` | Maximum daily link flow. | `source_plant_link_capacity` or `plant_zone_link_capacity`, keyed by the arc | Required, finite and non-negative for a usable link. |
| `transfer_cost_aud_per_ml` | `float \| None` | Variable transfer cost for each ML sent across the link. | None yet: not passed to preprocessing or the objective | Optional; when supplied, must be finite and non-negative. `null` or omission means the cost is unknown, not zero. |

### 7.2 Formulation mapping

| Contract value | Preprocessing output | Formulation role |
|---|---|---|
| `(source_id, plant_id)`, `(plant_id, zone_id)` | `source_plant_arcs`, `plant_zone_arcs` | Existing arc sets |
| `maximum_flow_ml_per_day` | `source_plant_link_capacity`, `plant_zone_link_capacity` | \(\overline{L}_{st}\), \(\overline{L}_{tz}\) |
| `transfer_cost_aud_per_ml` | Not mapped yet | Formulation eq. (1) has the arc transfer costs \(C_{st}\) and \(C_{tz}\), but preprocessing does not build them and [`model.py`](../src/model.py) has no transfer-cost term. |

---

## 8. `ScenarioData`

`ScenarioData` groups all inputs for one scenario. It is returned by the loader and consumed by preprocessing:

```python
scenario = load_scenario(path, strict=True)
parameters = preprocess_scenario(scenario)
```

| Field | Type | Purpose | Downstream use | Notes |
|---|---|---|---|---|
| `scenario_id` | `str` | Stable machine-readable scenario identifier. | Logging, testing and future result association | Should be non-empty and unique in the scenario catalogue. |
| `scenario_name` | `str` | Human-readable scenario title. | CLI and reporting | Descriptive only. |
| `status` | `str` | Lifecycle state such as `draft` or `approved`. | Governance and reporting | Does not independently control `is_ready`. |
| `description` | `str` | Explains scenario purpose and scope. | Documentation and UI | Not used mathematically. |
| `sources` | `tuple[SourceInput, ...]` | Ordered source collection. | Builds source parameters | IDs must be unique. |
| `plants` | `tuple[PlantInput, ...]` | Ordered plant collection. | Builds plant parameters | IDs must be unique. |
| `demand_zones` | `tuple[DemandZoneInput, ...]` | Ordered demand-zone collection. | Builds demand parameters | IDs must be unique. |
| `source_to_plant_links` | `tuple[SourcePlantLinkInput, ...]` | Source-to-plant topology. | Builds source-plant arcs and capacities | Duplicate and unknown references should be rejected. |
| `plant_to_zone_links` | `tuple[PlantZoneLinkInput, ...]` | Plant-to-zone topology. | Builds plant-zone arcs and capacities | Duplicate and unknown references should be rejected. |
| `quality_limits` | `dict[str, Any]` | Parameter definitions, limits, units and transformations. | Preprocessing creates model quality bounds | Parameter keys must match each usable source's `quality` keys. |
| `validation_issues` | `tuple[str, ...]` | Blocking loader issues. | Controls readiness and strict preprocessing | Empty means no blocking loader issues. |
| `is_ready` | computed property | Convenience readiness result. | CLI summaries and gating | True only when `validation_issues` is empty. |

There is no `treatment` dictionary: plant-level removal processes and inlet limits are carried by `PlantInput` ([§5](#5-plantinput)).

`is_ready=True` means the loader found no blocking issue under the current policy, so the scenario can be passed to preprocessing. This does not mean the model completes solving this scenario, i.e. neither feasibility nor optimal solution are concluded.

---

## 9. Adding a quality parameter

Adding a new parameter needs no change to the contract classes:

1. Add its definition to `quality_limits["parameters"]`, including `source_field` (and optionally `estimated_field` and `provenance_field`); see [`json_contracts/model_input_specification.md` §3.7](../json_contracts/model_input_specification.md#37-quality_limits--p-in-mathcalp).
2. Make sure the database view or inline source rows provide a value under that field for every usable source.
3. Use the `identity` transform, or add a new transform if the parameter does not blend linearly (the loader, preprocessing and postprocessing each list the supported transforms). Note here, either blending linearly or transformations must be mathematically appropriate and consistent with the current formulation.
4. Add focused tests for the transformation and feasibility.

No new `SourceInput` field, constructor change, unrelated model change or duplicate unit-bearing attribute should be needed.

---

## 10. Changing the contract

Before adding a field, confirm that:

1. it is a real scenario input;
2. its source is known;
3. its unit and validation rule are defined;
4. its downstream consumer exists;
5. the formulation requires it now;
6. it cannot be represented by an existing generic structure;
7. tests and documentation can describe its behaviour.

Do not add fields only because they may be useful later.

---

## 11. Known limitations

| Limitation | Effect | Possible improvement |
|---|---|---|
| `quality_limits` remains broadly typed | Misspelled nested keys are not caught statically | Introduce typed quality-limit classes when the shape stabilises |
| Dictionaries are mutable | `frozen=True` is not a deep freeze | Use immutable mappings or copy-on-construction |
| `enabled` filtering is not enforced by the dataclasses | Disabled records depend on loader/preprocessing discipline | Centralise filtering in one layer and test it |
| Status and origin values are free text | Typos are possible | Introduce enums when values stabilise |
| Constructors do not validate | Directly built test objects may be invalid | Add validated factories if needed |
