"""Unit tests for AquaBlend Pyomo sets, variables, and objective."""

from dataclasses import replace

import pyomo.environ as pyo
import pytest
import src.model as model_module
from src.model import define_sets, define_variables, set_objective
from src.preprocessing import ModelParameters


@pytest.fixture
def parameters() -> ModelParameters:
    """Return a small complete parameter object for component testing."""
    return ModelParameters(
        scenario_id="model_components_test",
        source_ids=("source_1", "source_2"),
        plant_ids=("plant_1",),
        zone_ids=("zone_1",),
        quality_parameter_ids=("turbidity",),
        source_plant_arcs=(
            ("source_1", "plant_1"),
            ("source_2", "plant_1"),
        ),
        plant_zone_arcs=(("plant_1", "zone_1"),),
        demand_by_zone={"zone_1": 30.0},
        source_fixed_cost={"source_1": 100.0, "source_2": 200.0},
        plant_fixed_cost={"plant_1": 50.0},
        source_unit_cost={"source_1": 2.0, "source_2": 3.0},
        plant_unit_treatment_cost={"plant_1": 0.5},
        source_min_withdrawal={"source_1": 0.0, "source_2": 0.0},
        source_max_withdrawal={"source_1": 100.0, "source_2": 100.0},
        plant_min_throughput={"plant_1": 0.0},
        plant_max_throughput={"plant_1": 200.0},
        source_plant_link_capacity={
            ("source_1", "plant_1"): 100.0,
            ("source_2", "plant_1"): 100.0,
        },
        plant_zone_link_capacity={("plant_1", "zone_1"): 200.0},
        source_quality={
            ("source_1", "turbidity"): 1.0,
            ("source_2", "turbidity"): 2.0,
        },
        quality_lower_bound={"turbidity": 0.0},
        quality_upper_bound={"turbidity": 5.0},
        # Two sequential processes remove turbidity
        inlet_quality_lb={("plant_1", "turbidity"): 0.0},
        inlet_quality_ub={("plant_1", "turbidity"): 12.0},
        removal_processes_by_plant={"plant_1": ("sedimentation", "filtration")},
        removal_process_order={
            ("plant_1", "turbidity"): ("sedimentation", "filtration"),
        },
        removal_stage_index={
            ("plant_1", "sedimentation", "turbidity"): 1,
            ("plant_1", "filtration", "turbidity"): 2,
        },
        removal_stage_count={("plant_1", "turbidity"): 2},
        removal_max_fraction={
            ("plant_1", "sedimentation", "turbidity"): 0.5,
            ("plant_1", "filtration", "turbidity"): 0.6,
        },
        removal_fixed_cost={
            ("plant_1", "sedimentation"): 1.0,
            ("plant_1", "filtration"): 2.0,
        },
        removal_unit_cost={
            ("plant_1", "sedimentation", "turbidity"): 0.1,
            ("plant_1", "filtration", "turbidity"): 0.2,
        },
        quality_units={"turbidity": "NTU"},
        warnings=(),
    )


@pytest.fixture
def model(parameters: ModelParameters) -> pyo.ConcreteModel:
    """Create a model with sets and variables for component testing."""
    instance = pyo.ConcreteModel(name="aquablend_component_test")
    define_sets(instance, parameters)
    define_variables(instance)
    return instance


def test_sets_match_model_parameters(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    assert tuple(model.S) == parameters.source_ids
    assert tuple(model.T) == parameters.plant_ids
    assert tuple(model.Z) == parameters.zone_ids
    assert tuple(model.P) == parameters.quality_parameter_ids
    assert tuple(model.ST) == parameters.source_plant_arcs
    assert tuple(model.TZ) == parameters.plant_zone_arcs
    assert set(model.TR) == {
        ("plant_1", "sedimentation"),
        ("plant_1", "filtration"),
    }
    assert set(model.TRP) == set(parameters.removal_stage_index)
    assert set(model.TPI) == {("plant_1", "turbidity", stage) for stage in range(3)}




def test_shared_variables_have_exact_indexes(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    assert set(model.alpha) == set(parameters.source_ids)
    assert set(model.a) == set(parameters.source_ids)
    assert set(model.beta) == set(parameters.plant_ids)
    assert set(model.b) == set(parameters.source_plant_arcs)
    assert set(model.c) == set(parameters.plant_zone_arcs)

    assert set(model.sigma) == {
        ("plant_1", process)
        for process in parameters.removal_processes_by_plant["plant_1"]
    }
    assert set(model.e) == set(parameters.removal_stage_index)
    assert set(model.l) == {
        ("plant_1", "turbidity", stage) for stage in range(3)
    }

    # Link activation variables are excluded from the approved formulation.
    assert not hasattr(model, "gamma")
    assert not hasattr(model, "delta")





def test_undeclared_source_plant_arc_does_not_create_variables(
    parameters: ModelParameters,
) -> None:
    """Create variables only for explicitly declared source-plant arcs."""
    sparse_parameters = replace(
        parameters,
        plant_ids=("plant_1", "plant_2"),
        source_plant_arcs=(
            ("source_1", "plant_1"),
            ("source_1", "plant_2"),
            ("source_2", "plant_1"),
        ),
        plant_zone_arcs=(
            ("plant_1", "zone_1"),
            ("plant_2", "zone_1"),
        ),
        plant_fixed_cost={
            "plant_1": 50.0,
            "plant_2": 60.0,
        },
        plant_unit_treatment_cost={
            "plant_1": 0.5,
            "plant_2": 0.6,
        },
        plant_min_throughput={
            "plant_1": 0.0,
            "plant_2": 0.0,
        },
        plant_max_throughput={
            "plant_1": 200.0,
            "plant_2": 200.0,
        },
        source_plant_link_capacity={
            ("source_1", "plant_1"): 100.0,
            ("source_1", "plant_2"): 100.0,
            ("source_2", "plant_1"): 100.0,
        },
        plant_zone_link_capacity={
            ("plant_1", "zone_1"): 200.0,
            ("plant_2", "zone_1"): 200.0,
        },
        # The second plant has no removal processes
        removal_processes_by_plant={
            **parameters.removal_processes_by_plant,
            "plant_2": (),
        },
        removal_process_order={
            **parameters.removal_process_order,
            ("plant_2", "turbidity"): (),
        },
        removal_stage_count={
            **parameters.removal_stage_count,
            ("plant_2", "turbidity"): 0,
        },
        inlet_quality_lb={**parameters.inlet_quality_lb, ("plant_2", "turbidity"): 0.0},
        inlet_quality_ub={
            **parameters.inlet_quality_ub,
            ("plant_2", "turbidity"): 12.0,
        },
    )

    sparse_model = pyo.ConcreteModel(name="sparse_network_test")
    define_sets(sparse_model, sparse_parameters)
    define_variables(sparse_model)

    assert set(sparse_model.b) == set(sparse_parameters.source_plant_arcs)
    assert ("source_2", "plant_2") not in sparse_model.b



def test_flow_variables_are_non_negative_and_continuous(
    model: pyo.ConcreteModel,
) -> None:
    for variable in model.a.values():
        assert variable.is_continuous()
        assert variable.lb == 0
        assert variable.ub is None

    for variable in model.b.values():
        assert variable.is_continuous()
        assert variable.lb == 0
        assert variable.ub is None

    for variable in model.c.values():
        assert variable.is_continuous()
        assert variable.lb == 0
        assert variable.ub is None



def test_activation_variables_are_binary(model: pyo.ConcreteModel) -> None:
    """Source, plant and removal-process activation variables must be binary."""
    for name in ("alpha", "beta", "sigma"):
        variables = getattr(model, name)
        assert len(variables) > 0
        assert all(variable.is_binary() for variable in variables.values())

        variables = getattr(model, name)
        assert len(variables) > 0
        assert all(variable.is_binary() for variable in variables.values())


def test_objective_is_minimisation(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    set_objective(model, parameters)
    assert model.total_cost.sense == pyo.minimize
    assert model.total_cost.expr.polynomial_degree() == 1


def test_objective_uses_all_six_cost_components(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    """Include source, plant and removal costs in the objective."""
    set_objective(model, parameters)

    # Set every variable to zero first to isolate the six objective terms.
    for variable in model.component_data_objects(pyo.Var):
        variable.set_value(0)

    model.a["source_1"].set_value(10.0)
    model.a["source_2"].set_value(20.0)
    model.alpha["source_1"].set_value(1)
    model.alpha["source_2"].set_value(1)
    model.beta["plant_1"].set_value(1)
    model.b["source_1", "plant_1"].set_value(10.0)
    model.b["source_2", "plant_1"].set_value(20.0)
    model.sigma["plant_1", "sedimentation"].set_value(1)
    model.sigma["plant_1", "filtration"].set_value(1)
    model.e["plant_1", "sedimentation", "turbidity"].set_value(5.0)
    model.e["plant_1", "filtration", "turbidity"].set_value(2.0)

    # Withdrawals 80 + source activation 300 + plant activation 50
    # + plant treatment 15 + process activation 3 + removal 0.9
    assert pyo.value(model.total_cost) == pytest.approx(448.9)


def test_objective_supports_one_source_connected_to_multiple_plants(
    parameters: ModelParameters,
) -> None:
    """Charge source withdrawal once and apply treatment costs at each plant."""
    params = replace(
        parameters,
        source_ids=("source_1",),
        plant_ids=("plant_1", "plant_2"),
        source_plant_arcs=(
            ("source_1", "plant_1"),
            ("source_1", "plant_2"),
        ),
        plant_zone_arcs=(
            ("plant_1", "zone_1"),
            ("plant_2", "zone_1"),
        ),
        demand_by_zone={"zone_1": 15.0},
        source_fixed_cost={"source_1": 7.0},
        plant_fixed_cost={"plant_1": 0.0, "plant_2": 0.0},
        source_unit_cost={"source_1": 2.0},
        plant_unit_treatment_cost={"plant_1": 1.0, "plant_2": 3.0},
        source_min_withdrawal={"source_1": 0.0},
        source_max_withdrawal={"source_1": 20.0},
        plant_min_throughput={"plant_1": 0.0, "plant_2": 0.0},
        plant_max_throughput={"plant_1": 10.0, "plant_2": 10.0},
        source_plant_link_capacity={
            ("source_1", "plant_1"): 10.0,
            ("source_1", "plant_2"): 10.0,
        },
        plant_zone_link_capacity={
            ("plant_1", "zone_1"): 10.0,
            ("plant_2", "zone_1"): 10.0,
        },
        source_quality={("source_1", "turbidity"): 1.0},
        removal_processes_by_plant={
            **parameters.removal_processes_by_plant,
            "plant_2": (),
        },
        removal_process_order={
            **parameters.removal_process_order,
            ("plant_2", "turbidity"): (),
        },
        removal_stage_count={
            **parameters.removal_stage_count,
            ("plant_2", "turbidity"): 0,
        },
        inlet_quality_lb={**parameters.inlet_quality_lb, ("plant_2", "turbidity"): 0.0},
        inlet_quality_ub={
            **parameters.inlet_quality_ub,
            ("plant_2", "turbidity"): 12.0,
        },
    )

    model = pyo.ConcreteModel(name="multiple_plant_objective_test")
    define_sets(model, params)
    define_variables(model)
    set_objective(model, params)

    # Removal terms are present but zero in this network-cost-only check
    for variable in model.component_data_objects(pyo.Var):
        variable.set_value(0)
    model.a["source_1"] = 15.0
    model.alpha["source_1"] = 1
    model.beta["plant_1"] = 1
    model.beta["plant_2"] = 1
    model.b["source_1", "plant_1"] = 10.0
    model.b["source_1", "plant_2"] = 5.0

    # Withdrawal 30 + source activation 7 + treatment 10 + 15 = 62
    assert pyo.value(model.total_cost) == pytest.approx(62.0)


def test_build_model_assembles_all_components(parameters: ModelParameters) -> None:
    """Build the full network and removal model from one parameter fixture."""
    model = model_module.build_model(parameters)

    for name in ("alpha", "a", "beta", "b", "c", "sigma", "e", "l"):
        assert hasattr(model, name)

    assert not hasattr(model, "gamma")
    assert not hasattr(model, "delta")

    assert set(model.TRP) == set(parameters.removal_stage_index)
    for name in (
        "demand_satisfaction",
        "inlet_quality_ub",
        "removal_load_balance",
        "removal_capability",
        "removal_activation",
        "quality_upper_bound",
        "total_cost",
    ):
        assert hasattr(model, name)


def test_build_model_rejects_missing_parameters() -> None:
    with pytest.raises(TypeError, match="ModelParameters cannot be None"):
        model_module.build_model(None)  # type: ignore[arg-type]


# Removal Sets, Variables and Costs


def test_removal_variables_are_non_negative_and_continuous(
    model: pyo.ConcreteModel,
) -> None:
    for name in ("e", "l"):
        for variable in getattr(model, name).values():
            assert variable.is_continuous()
            assert variable.lb == 0
            assert variable.ub is None


def test_removal_stage_indices_are_plant_specific(parameters: ModelParameters) -> None:
    """Stage numbers restart for each plant."""
    params = replace(
        parameters,
        plant_ids=("plant_1", "plant_2"),
        plant_fixed_cost={**parameters.plant_fixed_cost, "plant_2": 0.0},
        plant_unit_treatment_cost={
            **parameters.plant_unit_treatment_cost,
            "plant_2": 0.0,
        },
        plant_min_throughput={**parameters.plant_min_throughput, "plant_2": 0.0},
        plant_max_throughput={**parameters.plant_max_throughput, "plant_2": 200.0},
        removal_processes_by_plant={
            "plant_1": ("sedimentation", "filtration"),
            "plant_2": ("filter_2",),
        },
        removal_process_order={
            ("plant_1", "turbidity"): ("sedimentation", "filtration"),
            ("plant_2", "turbidity"): ("filter_2",),
        },
        removal_stage_index={
            **parameters.removal_stage_index,
            ("plant_2", "filter_2", "turbidity"): 1,
        },
        removal_stage_count={
            ("plant_1", "turbidity"): 2,
            ("plant_2", "turbidity"): 1,
        },
        removal_max_fraction={
            **parameters.removal_max_fraction,
            ("plant_2", "filter_2", "turbidity"): 0.4,
        },
        removal_fixed_cost={
            **parameters.removal_fixed_cost,
            ("plant_2", "filter_2"): 1.0,
        },
        removal_unit_cost={
            **parameters.removal_unit_cost,
            ("plant_2", "filter_2", "turbidity"): 0.2,
        },
        inlet_quality_lb={
            **parameters.inlet_quality_lb,
            ("plant_2", "turbidity"): 0.0,
        },
        inlet_quality_ub={
            **parameters.inlet_quality_ub,
            ("plant_2", "turbidity"): 12.0,
        },
    )
    model = pyo.ConcreteModel()
    define_sets(model, params)
    define_variables(model)

    assert ("plant_2", "filter_2") in model.TR
    assert ("plant_2", "turbidity", 1) in model.TPI
    assert ("plant_2", "turbidity", 2) not in model.TPI
    assert ("plant_2", "filter_2", "turbidity") in model.TRP


def test_removal_activation_is_shared_across_quality_parameters(
    parameters: ModelParameters,
) -> None:
    """A process uses one activation binary even when it removes two qualities."""
    params = replace(
        parameters,
        quality_parameter_ids=("turbidity", "alkalinity"),
        source_quality={
            **parameters.source_quality,
            ("source_1", "alkalinity"): 2.0,
            ("source_2", "alkalinity"): 2.0,
        },
        quality_lower_bound={**parameters.quality_lower_bound, "alkalinity": 0.0},
        quality_upper_bound={**parameters.quality_upper_bound, "alkalinity": 3.0},
        quality_units={**parameters.quality_units, "alkalinity": "mg/L CaCO3"},
        inlet_quality_lb={
            **parameters.inlet_quality_lb,
            ("plant_1", "alkalinity"): 0.0,
        },
        inlet_quality_ub={
            **parameters.inlet_quality_ub,
            ("plant_1", "alkalinity"): 4.0,
        },
        removal_process_order={
            **parameters.removal_process_order,
            ("plant_1", "alkalinity"): ("filtration",),
        },
        removal_stage_index={
            **parameters.removal_stage_index,
            ("plant_1", "filtration", "alkalinity"): 1,
        },
        removal_stage_count={
            **parameters.removal_stage_count,
            ("plant_1", "alkalinity"): 1,
        },
        removal_max_fraction={
            **parameters.removal_max_fraction,
            ("plant_1", "filtration", "alkalinity"): 0.2,
        },
        removal_unit_cost={
            **parameters.removal_unit_cost,
            ("plant_1", "filtration", "alkalinity"): 0.1,
        },
    )
    model = pyo.ConcreteModel()
    define_sets(model, params)
    define_variables(model)

    assert set(model.sigma) == {("plant_1", "sedimentation"), ("plant_1", "filtration")}
    assert ("plant_1", "filtration", "turbidity") in model.e
    assert ("plant_1", "filtration", "alkalinity") in model.e
    assert ("plant_1", "alkalinity", 1) in model.l


def test_removal_fixed_and_variable_cost_terms(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    """Changing a removal activation or load changes only its objective term."""
    set_objective(model, parameters)
    for variable in model.component_data_objects(pyo.Var):
        variable.set_value(0)

    base_cost = pyo.value(model.total_cost)
    model.sigma["plant_1", "sedimentation"] = 1
    assert pyo.value(model.total_cost) - base_cost == pytest.approx(1.0)

    model.e["plant_1", "sedimentation", "turbidity"] = 5
    assert pyo.value(model.total_cost) - base_cost == pytest.approx(1.0 + 0.1 * 5)
