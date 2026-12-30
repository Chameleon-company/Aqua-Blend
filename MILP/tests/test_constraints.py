"""Component tests for the AquaBlend Pyomo constraints."""

from dataclasses import replace

import pyomo.environ as pyo
import pytest
from src.model import build_model, solve
from src.preprocessing import ModelParameters


# Fixtures
@pytest.fixture
def parameters() -> ModelParameters:
    """Create a small parameter object for constraint testing."""
    return ModelParameters(
        scenario_id="constraints_test",
        source_ids=("S1", "S2"),
        plant_ids=("T1",),
        zone_ids=("Z1",),
        quality_parameter_ids=("turbidity",),
        source_plant_arcs=(
            ("S1", "T1"),
            ("S2", "T1"),
        ),
        plant_zone_arcs=(("T1", "Z1"),),
        demand_by_zone={"Z1": 30.0},
        source_fixed_cost={
            "S1": 10.0,
            "S2": 20.0,
        },
        plant_fixed_cost={"T1": 5.0},
        source_unit_cost={
            "S1": 1.0,
            "S2": 2.0,
        },
        plant_unit_treatment_cost={"T1": 0.5},
        source_min_withdrawal={
            "S1": 5.0,
            "S2": 0.0,
        },
        source_max_withdrawal={
            "S1": 40.0,
            "S2": 30.0,
        },
        plant_min_throughput={"T1": 0.0},
        plant_max_throughput={"T1": 60.0},
        source_plant_link_capacity={
            ("S1", "T1"): 40.0,
            ("S2", "T1"): 30.0,
        },
        plant_zone_link_capacity={("T1", "Z1"): 60.0},
        source_quality={
            ("S1", "turbidity"): 1.0,
            ("S2", "turbidity"): 4.0,
        },
        quality_lower_bound={"turbidity": 0.5},
        quality_upper_bound={"turbidity": 5.0},
        # Two sequential processes remove turbidity
        inlet_quality_lb={("T1", "turbidity"): 0.0},
        inlet_quality_ub={("T1", "turbidity"): 12.0},
        removal_processes_by_plant={"T1": ("sedimentation", "filtration")},
        removal_process_order={
            ("T1", "turbidity"): ("sedimentation", "filtration"),
        },
        removal_stage_index={
            ("T1", "sedimentation", "turbidity"): 1,
            ("T1", "filtration", "turbidity"): 2,
        },
        removal_stage_count={("T1", "turbidity"): 2},
        removal_max_fraction={
            ("T1", "sedimentation", "turbidity"): 0.5,
            ("T1", "filtration", "turbidity"): 0.6,
        },
        removal_fixed_cost={
            ("T1", "sedimentation"): 1.0,
            ("T1", "filtration"): 2.0,
        },
        removal_unit_cost={
            ("T1", "sedimentation", "turbidity"): 0.1,
            ("T1", "filtration", "turbidity"): 0.2,
        },
        quality_units={"turbidity": "NTU"},
        warnings=(),
    )


@pytest.fixture
def model(parameters: ModelParameters) -> pyo.ConcreteModel:
    """Build the Pyomo model used by each test."""
    return build_model(parameters)


@pytest.fixture
def two_plant_parameters(parameters: ModelParameters) -> ModelParameters:
    """Extend the main fixture with a second plant that has no removal stages."""
    return replace(
        parameters,
        plant_ids=("T1", "T2"),
        source_plant_arcs=(
            ("S1", "T1"),
            ("S1", "T2"),
            ("S2", "T1"),
            ("S2", "T2"),
        ),
        plant_zone_arcs=(
            ("T1", "Z1"),
            ("T2", "Z1"),
        ),
        source_min_withdrawal={"S1": 0.0, "S2": 0.0},
        plant_fixed_cost={
            "T1": 5.0,
            "T2": 5.0,
        },
        plant_unit_treatment_cost={
            "T1": 0.5,
            "T2": 0.0,
        },
        plant_min_throughput={
            "T1": 0.0,
            "T2": 0.0,
        },
        plant_max_throughput={
            "T1": 60.0,
            "T2": 60.0,
        },
        source_plant_link_capacity={
            ("S1", "T1"): 40.0,
            ("S1", "T2"): 40.0,
            ("S2", "T1"): 30.0,
            ("S2", "T2"): 30.0,
        },
        plant_zone_link_capacity={
            ("T1", "Z1"): 60.0,
            ("T2", "Z1"): 60.0,
        },
        removal_processes_by_plant={"T1": ("sedimentation", "filtration"), "T2": ()},
        removal_process_order={
            **parameters.removal_process_order,
            ("T2", "turbidity"): (),
        },
        removal_stage_count={**parameters.removal_stage_count, ("T2", "turbidity"): 0},
        inlet_quality_lb={**parameters.inlet_quality_lb, ("T2", "turbidity"): 0.0},
        inlet_quality_ub={**parameters.inlet_quality_ub, ("T2", "turbidity"): 12.0},
    )


@pytest.fixture
def two_plant_model(two_plant_parameters: ModelParameters) -> pyo.ConcreteModel:
    """A built, unsolved model over the two-plant network."""
    return build_model(two_plant_parameters)


@pytest.fixture
def separate_plants_parameters(
    two_plant_parameters: ModelParameters,
) -> ModelParameters:
    """The same two plants as in two_plant_parameters, but each is fed by one source and
    each plant feeds one zone. This is to test constraints that should be per plant but
    are written over the whole network.

    S2 is far higher in turbidity than S1 and the only route to Z2 is through T2, so
    T2's blend is S2 alone. A quality constraint written over the whole network would
    accept this, but a per-plant constraint should not.
    """
    return replace(
        two_plant_parameters,
        zone_ids=(
            "Z1",
            "Z2",
        ),
        source_plant_arcs=(
            ("S1", "T1"),
            ("S2", "T2"),
        ),
        plant_zone_arcs=(
            ("T1", "Z1"),
            ("T2", "Z2"),
        ),
        demand_by_zone={
            "Z1": 30.0,
            "Z2": 10.0,
        },
        source_plant_link_capacity={
            ("S1", "T1"): 40.0,
            ("S2", "T2"): 30.0,
        },
        plant_zone_link_capacity={
            ("T1", "Z1"): 60.0,
            ("T2", "Z2"): 60.0,
        },
        source_quality={
            ("S1", "turbidity"): 1.0,
            ("S2", "turbidity"): 9.0,
        },
    )


def without_removal(parameters: ModelParameters) -> ModelParameters:
    """Use untreated inlet water as the outlet for every plant and quality."""
    return replace(
        parameters,
        removal_processes_by_plant={t: () for t in parameters.plant_ids},
        removal_process_order={
            (t, p): ()
            for t in parameters.plant_ids
            for p in parameters.quality_parameter_ids
        },
        removal_stage_index={},
        removal_stage_count={
            (t, p): 0
            for t in parameters.plant_ids
            for p in parameters.quality_parameter_ids
        },
        removal_max_fraction={},
        removal_fixed_cost={},
        removal_unit_cost={},
    )


# Model Structure
def test_all_constraint_families_are_created(
    model: pyo.ConcreteModel,
) -> None:
    """Check that every expected constraint family is present."""
    expected = {
        "demand_satisfaction",
        "source_min_withdrawal",
        "source_max_withdrawal",
        "source_flow_balance",
        "plant_min_throughput",
        "plant_max_throughput",
        "plant_flow_balance",
        "source_plant_link_capacity",
        "plant_zone_link_capacity",
        "source_link_activation",
        "plant_link_activation",
        "quality_lower_bound",
        "quality_upper_bound",
        "inlet_quality_lb",
        "inlet_quality_ub",
        "initial_quality_load",
        "removal_load_balance",
        "removal_capability",
        "removal_activation",
    }

    actual = set(model.component_map(pyo.Constraint))

    assert expected <= actual


def test_constraint_indices_match_network(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    """Constraints must use only configured nodes, links and removal stages."""
    assert set(model.demand_satisfaction) == {"Z1"}
    assert set(model.source_min_withdrawal) == {"S1", "S2"}
    assert set(model.source_max_withdrawal) == {"S1", "S2"}
    assert set(model.source_flow_balance) == {"S1", "S2"}
    assert set(model.plant_min_throughput) == {"T1"}
    assert set(model.plant_max_throughput) == {"T1"}
    assert set(model.plant_flow_balance) == {"T1"}
    assert set(model.source_plant_link_capacity) == {("S1", "T1"), ("S2", "T1")}
    assert set(model.plant_zone_link_capacity) == {("T1", "Z1")}
    assert set(model.source_link_activation) == {("S1", "T1"), ("S2", "T1")}
    assert set(model.plant_link_activation) == {("T1", "Z1")}
    assert set(model.inlet_quality_lb) == {("T1", "turbidity")}
    assert set(model.inlet_quality_ub) == {("T1", "turbidity")}
    assert set(model.initial_quality_load) == {("T1", "turbidity")}
    assert set(model.removal_load_balance) == set(parameters.removal_stage_index)
    assert set(model.removal_capability) == set(parameters.removal_stage_index)
    assert set(model.removal_activation) == set(parameters.removal_stage_index)
    assert set(model.quality_lower_bound) == {("T1", "turbidity")}
    assert set(model.quality_upper_bound) == {("T1", "turbidity")}


def test_feasible_values_satisfy_all_constraints(
    model: pyo.ConcreteModel,
    parameters: ModelParameters,
) -> None:
    """Check a manually assigned feasible solution."""
    model.alpha["S1"].set_value(1)
    model.alpha["S2"].set_value(0)

    model.a["S1"].set_value(30.0)
    model.a["S2"].set_value(0.0)

    model.beta["T1"].set_value(1)

    model.gamma["S1", "T1"].set_value(1)
    model.gamma["S2", "T1"].set_value(0)

    model.b["S1", "T1"].set_value(30.0)
    model.b["S2", "T1"].set_value(0.0)

    model.delta["T1", "Z1"].set_value(1)
    model.c["T1", "Z1"].set_value(30.0)
    # No removal is chosen, so all stage loads equal the 30-unit inlet load.
    for process in parameters.removal_processes_by_plant["T1"]:
        model.sigma["T1", process].set_value(0)
        model.e["T1", process, "turbidity"].set_value(0.0)
    for stage in range(parameters.removal_stage_count["T1", "turbidity"] + 1):
        model.l["T1", "turbidity", stage].set_value(30.0)

    for constraint in model.component_data_objects(pyo.Constraint, active=True):
        body = pyo.value(constraint.body)

        if constraint.has_lb():
            assert body >= pyo.value(constraint.lower) - 1e-8

        if constraint.has_ub():
            assert body <= pyo.value(constraint.upper) + 1e-8


# Demand
def test_demand_constraint_rejects_shortfall(
    model: pyo.ConcreteModel,
) -> None:
    """Check that delivered flow cannot be lower than zone demand."""
    model.c["T1", "Z1"].set_value(29.0)

    constraint = model.demand_satisfaction["Z1"]

    assert pyo.value(constraint.body) < pyo.value(constraint.lower)


def test_zone_with_demand_and_no_supply_is_infeasible(
    two_plant_parameters: ModelParameters,
) -> None:
    """A zone with positive demand and no incoming supply is infeasible.

    This checks that a zone with no incoming arcs is marked infeasible rather than
    having its demand constraint skipped.
    """
    parameters = replace(
        two_plant_parameters,
        zone_ids=("Z1", "Z2"),
        demand_by_zone={"Z1": 30.0, "Z2": 10.0},
    )
    _, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


# Source Constraints
def test_inactive_source_forces_zero_withdrawal(
    model: pyo.ConcreteModel,
) -> None:
    """Check that an inactive source cannot have positive withdrawal."""
    model.alpha["S1"].set_value(0)
    model.a["S1"].set_value(1.0)

    constraint = model.source_max_withdrawal["S1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_active_source_below_minimum_withdrawal_is_rejected(
    model: pyo.ConcreteModel,
) -> None:
    """An active source cannot withdraw less than its minimum."""
    model.alpha["S1"].set_value(1)
    model.a["S1"].set_value(4.0)

    constraint = model.source_min_withdrawal["S1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_active_source_above_maximum_withdrawal_is_rejected(
    model: pyo.ConcreteModel,
) -> None:
    """An active source cannot withdraw more than its maximum."""
    model.alpha["S1"].set_value(1)
    model.a["S1"].set_value(41.0)

    constraint = model.source_max_withdrawal["S1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_source_balance_detects_unrouted_withdrawal(
    model: pyo.ConcreteModel,
) -> None:
    """Check that source withdrawal must equal source-to-plant flow."""
    model.a["S1"].set_value(20.0)
    model.b["S1", "T1"].set_value(15.0)

    constraint = model.source_flow_balance["S1"]

    assert pyo.value(constraint.body) != pytest.approx(0.0)


def test_unused_source_is_not_forced_to_its_minimum(
    two_plant_parameters: ModelParameters,
) -> None:
    """A source the model does not want to use does not draw anything, even if its
    minimum withdrawal is nonzero.

    Minimum withdrawal is conditional on activation. Without the binary an unused source
    would be forced to draw its minimum.
    """
    parameters = replace(
        two_plant_parameters,
        source_min_withdrawal={"S1": 0.0, "S2": 12.0},
        source_unit_cost={"S1": 1.0, "S2": 9.0},
    )
    model, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    assert pyo.value(model.alpha["S2"]) == pytest.approx(0.0)
    assert pyo.value(model.a["S2"]) == pytest.approx(0.0)


# Plant Constraints
def test_active_plant_above_maximum_throughput_is_rejected(
    two_plant_model: pyo.ConcreteModel,
) -> None:
    """An active plant cannot receive more than its maximum throughput."""
    two_plant_model.beta["T1"].set_value(1)
    two_plant_model.b["S1", "T1"].set_value(40.0)
    two_plant_model.b["S2", "T1"].set_value(30.0)

    constraint = two_plant_model.plant_max_throughput["T1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_expensive_plant_is_switched_off(
    two_plant_parameters: ModelParameters,
) -> None:
    """A plant that costs more to operate than the other is not used, and its activation binary is zero.

    Nothing else makes the model choose beta = 0, so without this the
    activation binary could be dropped from the throughput bounds unnoticed.
    """
    parameters = replace(
        two_plant_parameters,
        plant_fixed_cost={"T1": 5.0, "T2": 500.0},
    )
    model, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    assert pyo.value(model.beta["T2"]) == pytest.approx(0.0)
    assert pyo.value(model.c["T2", "Z1"]) == pytest.approx(0.0)
    assert sum(pyo.value(model.b[s, "T2"]) for s in model.S) == pytest.approx(0.0)


def test_plant_balance_rejects_unequal_flows(
    model: pyo.ConcreteModel,
) -> None:
    """Check that plant inflow must equal plant outflow."""
    model.b["S1", "T1"].set_value(30.0)
    model.b["S2", "T1"].set_value(0.0)
    model.c["T1", "Z1"].set_value(25.0)

    constraint = model.plant_flow_balance["T1"]

    assert pyo.value(constraint.body) != pytest.approx(0.0)


def test_unused_plant_is_not_forced_to_its_minimum(
    two_plant_parameters: ModelParameters,
) -> None:
    """Check that an inactive plant is not forced to meet its minimum throughput."""
    parameters = replace(
        two_plant_parameters,
        plant_min_throughput={"T1": 0.0, "T2": 12.0},
        plant_fixed_cost={"T1": 5.0, "T2": 500.0},
    )

    model, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    assert pyo.value(model.beta["T2"]) == pytest.approx(0.0)
    assert sum(pyo.value(model.b[s, "T2"]) for s in model.S) == pytest.approx(0.0)


def test_plant_minimum_throughput_forces_oversupply(
    parameters: ModelParameters,
) -> None:
    """Water entering a plant must leave it, even when demand is already met.

    Since demand is only a lower bound, the plant minimum throughput may force excess
    water to be delivered. This verifies that plant flow balance is an equality rather
    than an inequality that could absorb surplus flow.
    """
    params = replace(
        parameters,
        plant_min_throughput={"T1": 45.0},
    )

    model, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    inflow = sum(pyo.value(model.b[s, "T1"]) for s in model.S)
    delivered = pyo.value(model.c["T1", "Z1"])
    assert inflow == pytest.approx(45.0), "the plant minimum is respected"
    assert delivered == pytest.approx(inflow), "nothing is lost inside the plant"
    assert delivered > parameters.demand_by_zone["Z1"], "the surplus is delivered"


def test_flow_is_conserved_per_plant_not_network_wide(
    separate_plants_parameters: ModelParameters,
) -> None:
    """Flow must be conserved independently at each plant.

    Since Z2 can only be supplied through T2, meeting its demand requires flow from S2
    through T2. A network-wide balance alone could incorrectly allow T2 to deliver water
    that entered through T1.
    """
    parameters = replace(
        separate_plants_parameters,
        source_quality={
            ("S1", "turbidity"): 1.0,
            ("S2", "turbidity"): 1.0,
        },
    )
    model, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    assert pyo.value(model.a["S2"]) == pytest.approx(10.0)
    assert pyo.value(model.b["S2", "T2"]) == pytest.approx(10.0)
    assert pyo.value(model.c["T2", "Z2"]) == pytest.approx(10.0)


# Link Constraints / Activation
def test_closed_source_plant_link_rejects_positive_flow(
    model: pyo.ConcreteModel,
) -> None:
    """Check that flow cannot use an inactive source-to-plant link."""
    model.gamma["S1", "T1"].set_value(0)
    model.b["S1", "T1"].set_value(1.0)

    constraint = model.source_plant_link_capacity["S1", "T1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_closed_plant_zone_link_rejects_positive_flow(
    two_plant_model: pyo.ConcreteModel,
) -> None:
    """A closed plant-to-zone link cannot carry positive flow.

    Complements the corresponding source-to-plant test by checking the plant-to-zone
    capacity constraint.
    """
    two_plant_model.delta["T1", "Z1"].set_value(0)
    two_plant_model.c["T1", "Z1"].set_value(1.0)

    constraint = two_plant_model.plant_zone_link_capacity["T1", "Z1"]

    assert pyo.value(constraint.body) > pyo.value(constraint.upper)


def test_arc_cannot_be_open_when_its_node_is_off(
    two_plant_model: pyo.ConcreteModel,
) -> None:
    """An arc cannot be active when its upstream node is inactive.

    Setting the arc binary to one while its upstream node binary is zero must violate
    the activation constraint on both sides of the network.
    """
    two_plant_model.gamma["S1", "T1"].set_value(1)
    two_plant_model.alpha["S1"].set_value(0)
    source_side = two_plant_model.source_link_activation["S1", "T1"]
    assert pyo.value(source_side.body) > pyo.value(source_side.upper)

    two_plant_model.delta["T1", "Z1"].set_value(1)
    two_plant_model.beta["T1"].set_value(0)
    plant_side = two_plant_model.plant_link_activation["T1", "Z1"]
    assert pyo.value(plant_side.body) > pyo.value(plant_side.upper)


# Quality Constraints
def test_upper_quality_limits_apply_per_plant_not_network_wide(
    separate_plants_parameters: ModelParameters,
) -> None:
    """Upper quality limits must be enforced separately at each plant.

    T2 receives only S2 at 9 NTU, exceeding its limit of 5 NTU, even though the network-
    wide flow-weighted average is 3.0 NTU. A quality constraint written over every arc
    rather than per plant would accept this.
    """
    _, results = solve(separate_plants_parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


def test_lower_quality_limits_apply_per_plant_not_network_wide(
    separate_plants_parameters: ModelParameters,
) -> None:
    """Lower quality limits must also be enforced separately at each plant.

    T2 receives only S2 at 30 mg/L, below its lower limit of 40 mg/L, while the network-
    wide average is 52.5 mg/L. A network-wide lower-bound constraint would therefore
    incorrectly accept this solution.
    """
    params = without_removal(separate_plants_parameters)
    params = replace(
        params,
        quality_parameter_ids=("alkalinity",),
        source_quality={
            ("S1", "alkalinity"): 60.0,
            ("S2", "alkalinity"): 30.0,
        },
        quality_lower_bound={"alkalinity": 40.0},
        quality_upper_bound={"alkalinity": 200.0},
        inlet_quality_lb={(t, "alkalinity"): 0.0 for t in params.plant_ids},
        inlet_quality_ub={(t, "alkalinity"): 1e12 for t in params.plant_ids},
        removal_process_order={(t, "alkalinity"): () for t in params.plant_ids},
        removal_stage_count={(t, "alkalinity"): 0 for t in params.plant_ids},
        quality_units={"alkalinity": "mg/L CaCO3"},
    )
    _, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


def test_inlet_quality_limit_uses_flow_weighted_blend(
    parameters: ModelParameters,
) -> None:
    """Check that inlet quality limits the amount of cheaper, poorer-quality water."""
    params = replace(
        without_removal(parameters),
        demand_by_zone={"Z1": 30.0},
        source_quality={
            ("S1", "turbidity"): 1.0,
            ("S2", "turbidity"): 9.0,
        },
        source_unit_cost={"S1": 2.0, "S2": 1.0},
        source_fixed_cost={"S1": 0.0, "S2": 0.0},
        source_max_withdrawal={"S1": 30.0, "S2": 30.0},
        source_plant_link_capacity={
            ("S1", "T1"): 30.0,
            ("S2", "T1"): 30.0,
        },
        inlet_quality_ub={("T1", "turbidity"): 5.0},
        quality_upper_bound={"turbidity": 10.0},
    )

    model, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal

    # The cheaper source is limited to 15 ML/day by the inlet quality constraint.
    assert pyo.value(model.b["S1", "T1"]) == pytest.approx(15.0)
    assert pyo.value(model.b["S2", "T1"]) == pytest.approx(15.0)

    # The resulting blend has a turbidity of exactly 5 NTU.
    total_flow = sum(pyo.value(model.b[s, "T1"]) for s in model.S)
    quality_load = sum(
        params.source_quality[s, "turbidity"] * pyo.value(model.b[s, "T1"])
        for s in model.S
    )
    assert quality_load / total_flow == pytest.approx(5.0)




def test_valid_alkalinity_blend_without_removal(parameters):
    """Valid alkalinity blending remains feasible without removal."""
    params = replace(
        without_removal(parameters),
        demand_by_zone={"Z1": 30.0},
        quality_parameter_ids=("alkalinity",),
        source_quality={
            ("S1", "alkalinity"): 60.0,
            ("S2", "alkalinity"): 20.0,
        },
        source_unit_cost={"S1": 2.0, "S2": 1.0},
        source_fixed_cost={"S1": 0.0, "S2": 0.0},
        source_max_withdrawal={"S1": 30.0, "S2": 30.0},
        source_plant_link_capacity={
            ("S1", "T1"): 30.0,
            ("S2", "T1"): 30.0,
        },
        quality_lower_bound={"alkalinity": 40.0},
        quality_upper_bound={"alkalinity": 70.0},
        inlet_quality_lb={("T1", "alkalinity"): 0.0},
        inlet_quality_ub={("T1", "alkalinity"): 70.0},
        removal_process_order={("T1", "alkalinity"): ()},
        removal_stage_count={("T1", "alkalinity"): 0},
        quality_units={"alkalinity": "mg/L CaCO3"},
    )

    model, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal
    assert len(model.TRP) == 0

    assert pyo.value(model.b["S1", "T1"]) == pytest.approx(15.0)
    assert pyo.value(model.b["S2", "T1"]) == pytest.approx(15.0)

    total_flow = sum(pyo.value(model.b[s, "T1"]) for s in model.S)
    quality_load = sum(
        params.source_quality[s, "alkalinity"] * pyo.value(model.b[s, "T1"])
        for s in model.S
    )

    assert total_flow == pytest.approx(30.0)
    assert quality_load / total_flow == pytest.approx(40.0)


# pH Regression Tests
# Regression tests for the previous pH scaling issue.
# Hydrogen-ion concentrations are expressed in nmol/L to avoid solver tolerance problems.

PH_PARAMETER = "hydrogen_ion_concentration_nmol_l"


def _uniform_ph(
    parameters: ModelParameters,
    source_ph: float,
    lower_ph: float,
    upper_ph: float,
) -> ModelParameters:
    """Convert pH values and limits to hydrogen-ion concentration in nmol/L."""
    return replace(
        without_removal(parameters),
        quality_parameter_ids=(PH_PARAMETER,),
        source_quality={
            (source_id, PH_PARAMETER): 10.0 ** (9 - source_ph)
            for source_id in parameters.source_ids
        },
        # pH and hydrogen-ion concentration have an inverse relationship.
        quality_lower_bound={PH_PARAMETER: 10.0 ** (9 - upper_ph)},
        quality_upper_bound={PH_PARAMETER: 10.0 ** (9 - lower_ph)},
        inlet_quality_lb={(t, PH_PARAMETER): 0.0 for t in parameters.plant_ids},
        inlet_quality_ub={(t, PH_PARAMETER): 1e12 for t in parameters.plant_ids},
        removal_process_order={(t, PH_PARAMETER): () for t in parameters.plant_ids},
        removal_stage_count={(t, PH_PARAMETER): 0 for t in parameters.plant_ids},
        quality_units={PH_PARAMETER: "nmol/L"},
    )


def test_ph_above_upper_limit_is_infeasible(
    two_plant_parameters: ModelParameters,
) -> None:
    """Water above the maximum permitted pH must be rejected."""
    parameters = _uniform_ph(
        two_plant_parameters,
        source_ph=8.6,
        lower_ph=6.5,
        upper_ph=8.5,
    )

    _, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


def test_ph_below_lower_limit_is_infeasible(
    two_plant_parameters: ModelParameters,
) -> None:
    """Water below the minimum permitted pH must be rejected."""
    parameters = _uniform_ph(
        two_plant_parameters,
        source_ph=6.4,
        lower_ph=6.5,
        upper_ph=8.5,
    )

    _, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


def test_ph_within_limits_is_feasible(
    two_plant_parameters: ModelParameters,
) -> None:
    """Water within the permitted pH range must remain feasible."""
    parameters = _uniform_ph(
        two_plant_parameters,
        source_ph=7.5,
        lower_ph=6.5,
        upper_ph=8.5,
    )

    _, results = solve(parameters)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal


def removal_constraint_holds(constraint, tolerance=1e-7):
    """Check a single constructed constraint against deliberately assigned values."""
    body = pyo.value(constraint.body)
    lower = (
        pyo.value(constraint.lower) if constraint.lower is not None else float("-inf")
    )
    upper = (
        pyo.value(constraint.upper) if constraint.upper is not None else float("inf")
    )
    return lower - tolerance <= body <= upper + tolerance


def test_removal_inlet_load_and_stage_balance(parameters: ModelParameters) -> None:
    """Verify the inlet load and the first stage's remaining-load balance."""
    params = replace(
        parameters,
        source_quality={**parameters.source_quality, ("S1", "turbidity"): 10.0},
    )
    model = build_model(params)
    model.b["S1", "T1"] = 10
    model.b["S2", "T1"] = 0
    model.l["T1", "turbidity", 0] = 100
    model.e["T1", "sedimentation", "turbidity"] = 30
    model.l["T1", "turbidity", 1] = 70

    assert removal_constraint_holds(model.initial_quality_load["T1", "turbidity"])
    balance = model.removal_load_balance["T1", "sedimentation", "turbidity"]
    assert removal_constraint_holds(balance)
    model.l["T1", "turbidity", 1] = 75
    assert not removal_constraint_holds(balance)


def test_removal_capability_uses_previous_stage_load(model: pyo.ConcreteModel) -> None:
    """Filtration may remove at most 60% of the load after sedimentation."""
    model.l["T1", "turbidity", 1] = 50
    model.e["T1", "filtration", "turbidity"] = 30
    cap = model.removal_capability["T1", "filtration", "turbidity"]
    assert removal_constraint_holds(cap)
    model.e["T1", "filtration", "turbidity"] = 31
    assert not removal_constraint_holds(cap)


def test_inactive_removal_process_cannot_remove_load(model: pyo.ConcreteModel) -> None:
    """An inactive removal process must have zero removal load."""
    model.sigma["T1", "filtration"] = 0
    model.e["T1", "filtration", "turbidity"] = 1
    activation = model.removal_activation["T1", "filtration", "turbidity"]
    assert not removal_constraint_holds(activation)
    model.sigma["T1", "filtration"] = 1
    assert removal_constraint_holds(activation)


def test_inactive_multi_quality_process_blocks_both_parameters(
    parameters: ModelParameters,
) -> None:
    """The same activation decision must govern removal of each quality."""
    params = replace(
        parameters,
        quality_parameter_ids=("turbidity", "synthetic_parameter"),
        source_quality={
            **parameters.source_quality,
            ("S1", "synthetic_parameter"): 2.0,
            ("S2", "synthetic_parameter"): 2.0,
        },
        quality_lower_bound={**parameters.quality_lower_bound, "synthetic_parameter": 0.0},
        quality_upper_bound={**parameters.quality_upper_bound, "synthetic_parameter": 3.0},
        quality_units={**parameters.quality_units, "synthetic_parameter": "mg/L"},
        inlet_quality_lb={**parameters.inlet_quality_lb, ("T1", "synthetic_parameter"): 0.0},
        inlet_quality_ub={**parameters.inlet_quality_ub, ("T1", "synthetic_parameter"): 4.0},
        removal_process_order={
            **parameters.removal_process_order,
            ("T1", "synthetic_parameter"): ("filtration",),
        },
        removal_stage_index={
            **parameters.removal_stage_index,
            ("T1", "filtration", "synthetic_parameter"): 1,
        },
        removal_stage_count={**parameters.removal_stage_count, ("T1", "synthetic_parameter"): 1},
        removal_max_fraction={
            **parameters.removal_max_fraction,
            ("T1", "filtration", "synthetic_parameter"): 0.2,
        },
        removal_unit_cost={
            **parameters.removal_unit_cost,
            ("T1", "filtration", "synthetic_parameter"): 0.1,
        },
    )
    model = build_model(params)
    model.sigma["T1", "filtration"] = 0
    for quality in ("turbidity", "synthetic_parameter"):
        model.e["T1", "filtration", quality] = 1
        assert not removal_constraint_holds(
            model.removal_activation["T1", "filtration", quality]
        )

    model.sigma["T1", "filtration"] = 1
    for quality in ("turbidity", "synthetic_parameter"):
        assert removal_constraint_holds(
            model.removal_activation["T1", "filtration", quality]
        )


def test_inlet_treatability_is_checked_before_removal(
    parameters: ModelParameters,
) -> None:
    """Inlet limits apply to the incoming blend, before any removal stages."""
    params = replace(
        parameters,
        source_quality={**parameters.source_quality, ("S1", "turbidity"): 10.0},
    )
    model = build_model(params)
    model.b["S1", "T1"] = 10
    model.b["S2", "T1"] = 0
    assert removal_constraint_holds(model.inlet_quality_ub["T1", "turbidity"])

    for field, limit, name in (
        ("inlet_quality_ub", 9.0, "inlet_quality_ub"),
        ("inlet_quality_lb", 11.0, "inlet_quality_lb"),
    ):
        bounds = {**getattr(params, field), ("T1", "turbidity"): limit}
        altered = build_model(replace(params, **{field: bounds}))
        altered.b["S1", "T1"] = 10
        altered.b["S2", "T1"] = 0
        assert not removal_constraint_holds(getattr(altered, name)["T1", "turbidity"])


def test_outlet_limits_check_final_removal_stage(parameters: ModelParameters) -> None:
    """Regulatory outlet bounds use the final removal load, not inlet quality."""
    params = replace(
        parameters,
        quality_lower_bound={"turbidity": 2.0},
        quality_upper_bound={"turbidity": 8.0},
    )
    model = build_model(params)
    model.b["S1", "T1"] = 10
    model.b["S2", "T1"] = 0
    model.l["T1", "turbidity", 2] = 70  # Limits at 10 ML/day: 20 to 80 load units.
    lower = model.quality_lower_bound["T1", "turbidity"]
    upper = model.quality_upper_bound["T1", "turbidity"]
    assert removal_constraint_holds(lower)
    assert removal_constraint_holds(upper)
    model.l["T1", "turbidity", 2] = 90
    assert not removal_constraint_holds(upper)
    model.l["T1", "turbidity", 2] = 10
    assert not removal_constraint_holds(lower)


def test_no_removal_processes_use_stage_zero_for_outlet(
    parameters: ModelParameters,
) -> None:
    """Without removal stages, untreated inlet load must satisfy outlet limits."""
    params = without_removal(parameters)
    params = replace(
        params,
        source_quality={**params.source_quality, ("S1", "turbidity"): 10.0},
    )
    model = build_model(params)
    assert len(model.TR) == len(model.TRP) == 0
    assert set(model.TPI) == {("T1", "turbidity", 0)}

    model.b["S1", "T1"] = 10
    model.b["S2", "T1"] = 0
    model.l["T1", "turbidity", 0] = 100
    assert not removal_constraint_holds(model.quality_upper_bound["T1", "turbidity"])


def test_removal_process_inactive_when_outlet_quality_already_met(
    parameters: ModelParameters,
) -> None:
    """No removal processes should activate when inlet quality meets outlet limits."""
    params = replace(
        parameters,
        source_quality={**parameters.source_quality, ("S1", "turbidity"): 5.0},
        quality_lower_bound={"turbidity": 2.0},
        quality_upper_bound={"turbidity": 8.0},
    )

    model, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal

    for process in params.removal_processes_by_plant["T1"]:
        assert pyo.value(model.sigma["T1", process]) == pytest.approx(0.0)
        assert pyo.value(model.e["T1", process, "turbidity"]) == pytest.approx(0.0)


def test_insufficient_removal_capacity_is_infeasible(
    parameters: ModelParameters,
) -> None:
    """The model is infeasible when available removal cannot meet outlet limits.

    The maximum achievable removal is: 10(1 - 0.05) * (1 - 0.05) = 9.025,
    which exceeds the upper limit of 8.0, so no feasible solution exists.
    """
    params = replace(
        parameters,
        source_quality={
            ("S1", "turbidity"): 10.0,
            ("S2", "turbidity"): 10.0,
        },
        quality_lower_bound={"turbidity": 2.0},
        quality_upper_bound={"turbidity": 8.0},
        removal_max_fraction={
            **parameters.removal_max_fraction,
            ("T1", "sedimentation", "turbidity"): 0.05,
            ("T1", "filtration", "turbidity"): 0.05,
        },
    )

    _, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.infeasible


def test_removal_required_and_sufficient(
    parameters: ModelParameters,
) -> None:
    """The optimiser activates treatment when needed to meet outlet quality."""
    params = replace(
        parameters,
        source_quality={
            ("S1", "turbidity"): 10.0,
            ("S2", "turbidity"): 10.0,
        },
        quality_upper_bound={"turbidity": 8.0},
    )

    model, results = solve(params)

    assert results.solver.termination_condition == pyo.TerminationCondition.optimal

    # 30 ML/day at 10 NTU must be reduced to 8 NTU
    # Required removal = 30 * (10 - 8) = 60 load units
    assert pyo.value(model.plant_inflow["T1"]) == pytest.approx(30.0)
    assert pyo.value(model.sigma["T1", "sedimentation"]) == pytest.approx(1.0)
    assert pyo.value(model.sigma["T1", "filtration"]) == pytest.approx(0.0)
    assert pyo.value(model.e["T1", "sedimentation", "turbidity"]) == pytest.approx(60.0)
    assert pyo.value(model.l["T1", "turbidity", 2]) == pytest.approx(240.0)
