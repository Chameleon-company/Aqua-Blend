"""Validate the removal model against independently calculated examples.

The examples use one source, one plant, one demand zone, and 10 ML/day.
R1 and R3 remove turbidity and synthetic_parameter and R2 removes turbidity only.

Tests cover:
- Fixed removal example: reproduce the specified removal quantities and loads $320/day
    (reference: MILP/docs/hand_check_fixed_removal.pdf)
- Optimal removal example: verify the minimum cost of $246/day
    (reference: MILP/docs/hand_check_optimised_removal.pdf)
- Alternative removal example: verify the R2 + R3 cost of $314/day with R1 off
    (reference: MILP/docs/hand_check_optimised_removal.pdf page 9)

Inputs are provided directly as ModelParameters, bypassing data loading
and preprocessing.

Run from MILP/: python -m pytest tests/test_removal_hand_checked_examples.py -v
"""

import pyomo.environ as pyo
import pytest
from pyomo.opt import TerminationCondition

from src.model import build_model
from src.preprocessing import ModelParameters

# Fixed removal example: (plant, process, quality): removal quantities are given rather than optimised
FIXED_REMOVAL = {
    ("T", "R1", "turbidity"): 18.0,
    ("T", "R2", "turbidity"): 30.0,
    ("T", "R3", "turbidity"): 12.0,
    ("T", "R1", "synthetic_parameter"): 10.0,
    ("T", "R3", "synthetic_parameter"): 16.0,
}

# Expected loads at the inlet (stage 0) and after each applicable process
FIXED_LOADS = {
    ("T", "turbidity", 0): 88.0,
    ("T", "turbidity", 1): 70.0,
    ("T", "turbidity", 2): 40.0,
    ("T", "turbidity", 3): 28.0,
    ("T", "synthetic_parameter", 0): 90.0,
    ("T", "synthetic_parameter", 1): 80.0,
    ("T", "synthetic_parameter", 2): 64.0,
}

# Optimal removal example: independently calculated optimum
OPTIMAL_REMOVAL = {
    ("T", "R1", "turbidity"): 22.0,
    ("T", "R2", "turbidity"): 33.0,
    ("T", "R3", "turbidity"): 3.0,
    ("T", "R1", "synthetic_parameter"): 18.0,
    ("T", "R3", "synthetic_parameter"): 2.0,
}

OPTIMAL_LOADS = {
    ("T", "turbidity", 0): 88.0,
    ("T", "turbidity", 1): 66.0,
    ("T", "turbidity", 2): 33.0,
    ("T", "turbidity", 3): 30.0,
    ("T", "synthetic_parameter", 0): 90.0,
    ("T", "synthetic_parameter", 1): 72.0,
    ("T", "synthetic_parameter", 2): 70.0,
}

# Alternative removal example: only R2 and R3 are active
ALTERNATIVE_REMOVAL = {
    ("T", "R1", "turbidity"): 0.0,
    ("T", "R2", "turbidity"): 44.0,
    ("T", "R3", "turbidity"): 14.0,
    ("T", "R1", "synthetic_parameter"): 0.0,
    ("T", "R3", "synthetic_parameter"): 20.0,
}

ALTERNATIVE_LOADS = {
    ("T", "turbidity", 0): 88.0,
    ("T", "turbidity", 1): 88.0,
    ("T", "turbidity", 2): 44.0,
    ("T", "turbidity", 3): 30.0,
    ("T", "synthetic_parameter", 0): 90.0,
    ("T", "synthetic_parameter", 1): 90.0,
    ("T", "synthetic_parameter", 2): 70.0,
}


def example_parameters() -> ModelParameters:
    """Build the shared input scenario with stage indices already resolved."""
    return ModelParameters(
        scenario_id="hand_worked_removal_example",
        source_ids=("S",),
        plant_ids=("T",),
        zone_ids=("Z",),
        quality_parameter_ids=("turbidity", "synthetic_parameter"),
        source_plant_arcs=(("S", "T"),),
        plant_zone_arcs=(("T", "Z"),),
        demand_by_zone={"Z": 10.0},
        source_min_withdrawal={"S": 0.0},
        source_max_withdrawal={"S": 12.0},
        plant_min_throughput={"T": 0.0},
        plant_max_throughput={"T": 12.0},
        source_plant_link_capacity={("S", "T"): 12.0},
        plant_zone_link_capacity={("T", "Z"): 12.0},
        source_quality={("S", "turbidity"): 8.8, ("S", "synthetic_parameter"): 9.0},
        # Inlet limits apply before treatment; outlet limits apply afterward
        inlet_quality_lb={
            ("T", "turbidity"): 0.0,
            ("T", "synthetic_parameter"): 0.0,
        },
        inlet_quality_ub={
            ("T", "turbidity"): 10.0,
            ("T", "synthetic_parameter"): 12.0,
        },
        quality_lower_bound={"turbidity": 0.0, "synthetic_parameter": 0.0},
        quality_upper_bound={"turbidity": 3.0, "synthetic_parameter": 7.0},
        # Physical order is R1 -> R2 -> R3, but R2 has no synthetic_parameter stage
        removal_processes_by_plant={"T": ("R1", "R2", "R3")},
        removal_process_order={
            ("T", "turbidity"): ("R1", "R2", "R3"),
            ("T", "synthetic_parameter"): ("R1", "R3"),
        },
        removal_stage_index={
            ("T", "R1", "turbidity"): 1,
            ("T", "R2", "turbidity"): 2,
            ("T", "R3", "turbidity"): 3,
            ("T", "R1", "synthetic_parameter"): 1,
            ("T", "R3", "synthetic_parameter"): 2,
        },
        removal_stage_count={
            ("T", "turbidity"): 3,
            ("T", "synthetic_parameter"): 2,
        },
        # Each removal is limited to a fraction of the preceding stage's load
        removal_max_fraction={
            ("T", "R1", "turbidity"): 0.25,
            ("T", "R2", "turbidity"): 0.50,
            ("T", "R3", "turbidity"): 0.40,
            ("T", "R1", "synthetic_parameter"): 0.20,
            ("T", "R3", "synthetic_parameter"): 0.25,
        },
        # Only removal costs are specified in the example - other costs are zero
        source_fixed_cost={"S": 0.0},
        source_unit_cost={"S": 0.0},
        plant_fixed_cost={"T": 0.0},
        plant_unit_treatment_cost={"T": 0.0},
        removal_fixed_cost={
            ("T", "R1"): 30.0,
            ("T", "R2"): 40.0,
            ("T", "R3"): 50.0,
        },
        removal_unit_cost={
            ("T", "R1", "turbidity"): 1.0,
            ("T", "R2", "turbidity"): 2.0,
            ("T", "R3", "turbidity"): 4.0,
            ("T", "R1", "synthetic_parameter"): 1.0,
            ("T", "R3", "synthetic_parameter"): 4.0,
        },
        quality_units={
            "turbidity": "NTU",
            "synthetic_parameter": "mg/L",
        },
        warnings=(),
    )


def solve_example(model):
    """Solve the prepared model and load an optimal solution."""
    solver = pyo.SolverFactory("appsi_highs")
    if not solver.available(exception_flag=False):
        pytest.skip("HiGHS is not installed")

    result = solver.solve(model, load_solutions=False)
    assert result.solver.termination_condition == TerminationCondition.optimal
    model.solutions.load_from(result)


def check_removal_and_loads(model, expected_removal, expected_loads):
    """Check process removals and the remaining loads after each stage."""
    for key, expected in expected_removal.items():
        assert pyo.value(model.e[key]) == pytest.approx(expected), key
    for key, expected in expected_loads.items():
        assert pyo.value(model.l[key]) == pytest.approx(expected), key


def check_water_flows(model):
    """Check that conservation constraints determine both 10 ML/day flows."""
    assert pyo.value(model.a["S"]) == pytest.approx(10.0)
    assert pyo.value(model.c["T", "Z"]) == pytest.approx(10.0)


def test_fixed_removal_example():
    """Reproduce the stage loads with the hand-worked removals fixed."""
    model = build_model(example_parameters())

    # Fix the source-to-plant flow used in the example and derive other flows
    model.b["S", "T"].fix(10.0)

    # Keep removals fixed so this checks the removal calculations (§6.8), not optimisation
    for key, amount in FIXED_REMOVAL.items():
        model.e[key].fix(amount)

    # Synthetic parameter skips R2 - stage counts therefore differ by parameter
    assert ("T", "R2", "synthetic_parameter") not in model.TRP
    assert set(model.TPI) == set(FIXED_LOADS)

    solve_example(model)
    check_water_flows(model)
    check_removal_and_loads(model, FIXED_REMOVAL, FIXED_LOADS)

    # Positive removal at each process requires all three to be activated
    for process_id in ("R1", "R2", "R3"):
        assert pyo.value(model.sigma["T", process_id]) == pytest.approx(1.0)

    # Inlet load = source concentration x 10 ML/day
    assert pyo.value(model.inlet_quality_load["T", "turbidity"]) == pytest.approx(88.0)
    assert pyo.value(model.inlet_quality_load["T", "synthetic_parameter"]) == pytest.approx(90.0)
    assert pyo.value(model.l["T", "turbidity", 3]) / 10.0 == pytest.approx(2.8)
    assert pyo.value(model.l["T", "synthetic_parameter", 2]) / 10.0 == pytest.approx(6.4)

    # The fixed example costs $320/day under the example's cost assumptions
    assert pyo.value(model.total_cost) == pytest.approx(320.0)


def test_optimal_removal_example():
    """Verify that unrestricted removal decisions achieve the $246/day optimum."""
    p = example_parameters()
    model = build_model(p)

    # Fix only the example's flow - removals and activations remain decisions
    model.b["S", "T"].fix(10.0)

    assert ("T", "R2", "synthetic_parameter") not in model.TRP

    solve_example(model)
    check_water_flows(model)

    # The hand-worked optimum uses every process, at the stated removals
    for process_id in ("R1", "R2", "R3"):
        assert pyo.value(model.sigma["T", process_id]) == pytest.approx(1.0)
    check_removal_and_loads(model, OPTIMAL_REMOVAL, OPTIMAL_LOADS)

    # At the minimum cost, both outlet concentrations meet their upper limits
    assert pyo.value(model.l["T", "turbidity", 3]) / 10.0 == pytest.approx(3.0)
    assert pyo.value(model.l["T", "synthetic_parameter", 2]) / 10.0 == pytest.approx(7.0)

    # $120/day activation + $126/day removal = $246/day total
    assert pyo.value(model.total_cost) == pytest.approx(246.0)

    # Verify per-process totals, not just the combined objective value
    for process_id, expected_cost in (("R1", 70.0), ("R2", 106.0), ("R3", 70.0)):
        fixed = p.removal_fixed_cost["T", process_id] * pyo.value(
            model.sigma["T", process_id]
        )
        variable = sum(
            p.removal_unit_cost[t, r, quality] * pyo.value(model.e[t, r, quality])
            for t, r, quality in model.TRP
            if r == process_id
        )
        assert fixed + variable == pytest.approx(expected_cost), process_id


def test_alternative_removal_example():
    """Check the $314/day alternative with only R2 and R3 active."""
    model = build_model(example_parameters())
    model.b["S", "T"].fix(10.0)

    # Fix the process combination, but optimise removal amounts within it
    model.sigma["T", "R1"].fix(0)
    model.sigma["T", "R2"].fix(1)
    model.sigma["T", "R3"].fix(1)

    solve_example(model)
    check_water_flows(model)
    check_removal_and_loads(model, ALTERNATIVE_REMOVAL, ALTERNATIVE_LOADS)

    # This option is feasible but costs more than using all three processes
    assert pyo.value(model.total_cost) == pytest.approx(314.0)
