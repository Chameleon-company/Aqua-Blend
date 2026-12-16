"""Integration tests for the Pyomo and HiGHS solver."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pyomo.environ as pyo
import pytest
from pyomo.opt import TerminationCondition
from src.model import solve
from src.pipeline import _model_has_loaded_values
from src.postprocessing import postprocess_solution
from src.contracts.solved_data import InputValidationPolicy, LoaderValidation
from src.preprocessing import ModelParameters


def make_parameters(demand: float = 30.0) -> ModelParameters:
    """Create a small parameter set for solver testing."""
    return ModelParameters(
        scenario_id="solver_test",
        source_ids=("S1", "S2"),
        plant_ids=("T1",),
        zone_ids=("Z1",),
        quality_parameter_ids=("turbidity",),
        source_plant_arcs=(
            ("S1", "T1"),
            ("S2", "T1"),
        ),
        plant_zone_arcs=(("T1", "Z1"),),
        demand_by_zone={
            "Z1": demand,
        },
        source_fixed_cost={
            "S1": 10.0,
            "S2": 20.0,
        },
        plant_fixed_cost={
            "T1": 5.0,
        },
        source_unit_cost={
            "S1": 1.0,
            "S2": 2.0,
        },
        plant_unit_treatment_cost={
            "T1": 0.5,
        },
        source_min_withdrawal={
            "S1": 5.0,
            "S2": 0.0,
        },
        source_max_withdrawal={
            "S1": 40.0,
            "S2": 30.0,
        },
        plant_min_throughput={
            "T1": 0.0,
        },
        plant_max_throughput={
            "T1": 60.0,
        },
        source_plant_link_capacity={
            ("S1", "T1"): 40.0,
            ("S2", "T1"): 30.0,
        },
        plant_zone_link_capacity={
            ("T1", "Z1"): 60.0,
        },
        source_quality={
            ("S1", "turbidity"): 1.0,
            ("S2", "turbidity"): 4.0,
        },
        quality_lower_bound={
            "turbidity": 0.0,
        },
        quality_upper_bound={
            "turbidity": 5.0,
        },
        quality_units={
            "turbidity": "NTU",
        },
        # No removal processes are needed for these solver tests.
        inlet_quality_lb={("T1", "turbidity"): 0.0},
        inlet_quality_ub={("T1", "turbidity"): 5.0},
        removal_processes_by_plant={"T1": ()},
        removal_process_order={("T1", "turbidity"): ()},
        removal_stage_index={},
        removal_stage_count={("T1", "turbidity"): 0},
        removal_max_fraction={},
        removal_fixed_cost={},
        removal_unit_cost={},
        warnings=(),
    )


def test_solve_returns_optimal_model_and_results() -> None:
    """Check that HiGHS solves a feasible AquaBlend model."""
    model, results = solve(make_parameters())

    assert results.solver.termination_condition == TerminationCondition.optimal
    assert pyo.value(model.total_cost) == pytest.approx(60.0)

    assert pyo.value(model.alpha["S1"]) == pytest.approx(1.0)
    assert pyo.value(model.a["S1"]) == pytest.approx(30.0)
    assert pyo.value(model.b["S1", "T1"]) == pytest.approx(30.0)
    assert pyo.value(model.c["T1", "Z1"]) == pytest.approx(30.0)


def test_solve_reports_infeasible_model() -> None:
    """Check that impossible demand returns an infeasible status."""
    model, results = solve(make_parameters(demand=70.0))

    assert model is not None
    assert results.solver.termination_condition == TerminationCondition.infeasible
    assert all(variable.value is None for variable in model.component_data_objects(pyo.Var))


def test_solver_uses_second_source_when_first_reaches_capacity() -> None:
    """Check that additional demand is supplied by the second source."""
    model, results = solve(make_parameters(demand=50.0))

    assert results.solver.termination_condition == TerminationCondition.optimal

    assert pyo.value(model.a["S1"]) == pytest.approx(40.0)
    assert pyo.value(model.a["S2"]) == pytest.approx(10.0)

    assert pyo.value(model.b["S1", "T1"]) == pytest.approx(40.0)
    assert pyo.value(model.b["S2", "T1"]) == pytest.approx(10.0)

    assert pyo.value(model.c["T1", "Z1"]) == pytest.approx(50.0)

@pytest.mark.parametrize("fraction", [0.0, 0.5])
def test_removal_activation_with_or_without_capability(fraction):
    parameters = replace(
        make_parameters(),
        removal_processes_by_plant={"T1": ("R1",)},
        removal_process_order={("T1", "turbidity"): ("R1",)},
        removal_stage_index={("T1", "R1", "turbidity"): 1},
        removal_stage_count={("T1", "turbidity"): 1},
        removal_max_fraction={("T1", "R1", "turbidity"): fraction},
        removal_fixed_cost={("T1", "R1"): 0.0},
        removal_unit_cost={("T1", "R1", "turbidity"): 0.0},
    )

    model, results = solve(parameters)
    assert results.solver.termination_condition == TerminationCondition.optimal
    assert model.sigma["T1", "R1"].fixed == (fraction == 0.0)
    if fraction == 0.0:
        assert model.sigma["T1", "R1"].value == 0

    assert _model_has_loaded_values(model)
    assert pyo.value(model.total_cost) == pytest.approx(60.0)

def test_postprocessing_returns_infeasible_result():
    parameters = make_parameters(demand=70.0)
    model, results = solve(parameters)
    scenario = SimpleNamespace(
        scenario_id=parameters.scenario_id,
        status="ready",
        sources=(),
        quality_limits={"parameters": {}},
        input_validation_policy=InputValidationPolicy(True, True, True, True),
        loader_validation=LoaderValidation("PASSED", True, (), ())
    )

    # Stale values must not be interpreted as a valid solution.
    model.a["S1"].set_value(30.0)
    solved = postprocess_solution(scenario, parameters, model, results)

    assert solved.solver.status == "infeasible"
    assert not solved.solver.is_feasible
    assert not solved.solver.is_optimal
    assert solved.solver.objective_value is None
    assert solved.summary.total_delivered_ml_per_day == 0.0
    assert solved.summary.total_withdrawal_ml_per_day == 0.0
    assert not solved.summary.costs.cost_reconciles
    assert solved.validation.output_consistency.status == "NOT_RUN"