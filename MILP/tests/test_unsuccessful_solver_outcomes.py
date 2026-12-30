"""Tests for handling unsuccessful solver outcomes.

These tests verify that the solver, postprocessing and pipeline safely
handle unsuccessful optimisation outcomes without reporting invalid
solutions as successful.

"""
from types import SimpleNamespace
from unittest.mock import Mock
import pyomo.environ as pyo
import pytest
from pyomo.opt import SolverResults,SolverStatus, TerminationCondition
from src import model as model_module
from src import pipeline, postprocessing

def solver_results(status, termination):
    results = SolverResults()
    results.solver.status = status
    results.solver.termination_condition = termination
    return results

def small_model():
    model = pyo.ConcreteModel()
    model.alpha = pyo.Var(["S1"], domain=pyo.Binary)
    model.a = pyo.Var(["S1"], domain=pyo.NonNegativeReals)
    model.l = pyo.Var([0], domain=pyo.NonNegativeReals)
    # The other required components may have empty index sets.
    for name in ("beta", "b", "c", "sigma", "e"):
        setattr(model, name, pyo.Var([]))
    model.total_cost = pyo.Objective(expr=model.a["S1"])
    return model

def complete_model():
    model = small_model()
    model.alpha["S1"].set_value(1)
    model.a["S1"].set_value(10)
    model.l[0].set_value(20)
    return model

UNSUCCESSFUL = [
    (SolverStatus.warning, TerminationCondition.infeasible),
    (SolverStatus.warning, TerminationCondition.unbounded),
    (SolverStatus.warning, TerminationCondition.infeasibleOrUnbounded),
    (SolverStatus.aborted, TerminationCondition.maxTimeLimit),
    (SolverStatus.aborted, TerminationCondition.userInterrupt),
    (SolverStatus.error, TerminationCondition.solverFailure),
    (SolverStatus.unknown, TerminationCondition.unknown),
    (SolverStatus.error, TerminationCondition.feasible),
    (SolverStatus.error, TerminationCondition.optimal),
]

@pytest.mark.parametrize("status,termination", UNSUCCESSFUL)
def test_solve_does_not_load_unsuccessful_result(monkeypatch, status, termination):
    model = small_model()
    load = Mock()
    monkeypatch.setattr(model.solutions, "load_from", load)
    solver = Mock()
    solver.available.return_value = True
    solver.solve.return_value = solver_results(status, termination)
    monkeypatch.setattr(model_module, "build_model", lambda p: model)
    monkeypatch.setattr(model_module.pyo, "SolverFactory", lambda name: solver)

    _, results = model_module.solve(object())
    assert results.solver.termination_condition == termination

    assert solver.solve.call_args.kwargs["load_solutions"] is False
    load.assert_not_called()
    assert all(v.value is None for v in model.component_data_objects(pyo.Var))

def test_unavailable_solver_raises(monkeypatch):
    solver = Mock()
    solver.available.return_value = False
    monkeypatch.setattr(model_module, "build_model", lambda p: small_model())
    monkeypatch.setattr(model_module.pyo, "SolverFactory", lambda name: solver)
    with pytest.raises(RuntimeError, match="unavailable"):
        model_module.solve(object())
    solver.solve.assert_not_called()

@pytest.mark.parametrize("status,termination", UNSUCCESSFUL)
def test_unsuccessful_status_never_reports_feasible_or_objective(status, termination):
    # Even if stale numerical values exist, a failed solver must not expose them.
    _, feasible, optimal, objective = postprocessing._extract_solver_status(
        complete_model(), solver_results(status, termination)
    )
    assert feasible is False
    assert optimal is False
    assert objective is None

@pytest.mark.parametrize("termination,expected_optimal", [
    (TerminationCondition.optimal, True),
    (TerminationCondition.feasible, False),
])
def test_successful_status_preserves_valid_objective(termination, expected_optimal):
    _, feasible, optimal, objective = postprocessing._extract_solver_status(
        complete_model(), solver_results(SolverStatus.ok, termination)
    )
    assert feasible is True
    assert optimal is expected_optimal
    assert objective == pytest.approx(10.0)

@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -float("inf")])
def test_invalid_objective_is_not_accepted(value):
    model = complete_model()
    model.a["S1"].set_value(value, skip_validation=True)
    with pytest.raises(postprocessing.PostprocessingError, match="finite objective"):
        postprocessing._extract_solver_status(
            model, solver_results(SolverStatus.ok, TerminationCondition.optimal)
        )

def test_no_loaded_values():
    assert pipeline._model_has_loaded_values(small_model()) is False

def test_complete_loaded_values():
    assert pipeline._model_has_loaded_values(complete_model()) is True

def test_zero_is_a_valid_loaded_value():
    model = complete_model()
    for variable in model.component_data_objects(pyo.Var):
        variable.set_value(0)
    assert pipeline._model_has_loaded_values(model) is True

@pytest.mark.parametrize("component,index", [("a", "S1"), ("l", 0)])
@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -float("inf")])
def test_partial_or_nonfinite_values_are_not_complete(component, index, value):
    model = complete_model()
    getattr(model, component)[index].set_value(value, skip_validation=True)
    assert pipeline._model_has_loaded_values(model) is False

def test_feasible_result_without_loaded_values_is_rejected(monkeypatch):
    model = small_model()
    # Simulate a loader returning normally but leaving decision values unset.
    monkeypatch.setattr(model.solutions, "load_from", Mock())
    with pytest.raises(RuntimeError):
        pipeline._ensure_feasible_solution_loaded(
            model, solver_results(SolverStatus.ok, TerminationCondition.feasible)
        )

def test_solution_loading_exception_is_reported(monkeypatch):
    model = small_model()
    monkeypatch.setattr(model.solutions, "load_from", Mock(side_effect=ValueError("no solution")))
    with pytest.raises(RuntimeError):
        pipeline._ensure_feasible_solution_loaded(
            model, solver_results(SolverStatus.ok, TerminationCondition.optimal)
        )

@pytest.fixture
def prepared():
    return SimpleNamespace(
        parameters=object(), scenario=object(), execution_key="test-key",
        snapshot=SimpleNamespace(id="input-1", run_external_id="run-1",
                                 scenario_external_id="scenario-1", canonical_input_json={},
                                 run_database_id=1, scenario_database_id=2),
    )

def test_pipeline_wraps_solver_exception(monkeypatch, prepared):
    monkeypatch.setattr(pipeline, "solve", Mock(side_effect=RuntimeError("solver crashed")))
    postprocess = Mock()
    monkeypatch.setattr(pipeline, "postprocess_solution", postprocess)
    with pytest.raises(pipeline.PipelineStageError, match="solver crashed") as exc:
        pipeline.solve_prepared_input(prepared)
    assert exc.value.stage == "SOLVING"
    assert exc.value.run_id == "run-1"
    postprocess.assert_not_called()

@pytest.mark.parametrize("status,termination",
    [
        (status, termination)
        for status, termination in UNSUCCESSFUL
        if termination != TerminationCondition.infeasible
    ],
)
def test_pipeline_rejects_unsuccessful_termination(monkeypatch, prepared, status, termination):
    monkeypatch.setattr(pipeline, "solve", Mock(return_value=(small_model(), solver_results(status, termination))))
    monkeypatch.setattr(pipeline, "_postprocessing_scenario_view", Mock())
    monkeypatch.setattr(pipeline, "_postprocessing_parameters_view", Mock())
    monkeypatch.setattr(pipeline, "postprocess_solution", Mock(return_value=SimpleNamespace(
        solver=SimpleNamespace(is_feasible=False, is_optimal=False, objective_value=None),
        validation=SimpleNamespace(output_consistency=SimpleNamespace(status="FAILED")),
    )))
    monkeypatch.setattr(pipeline, "_finalise_postprocessed_output", lambda solved, **kwargs: solved)
    with pytest.raises(pipeline.PipelineStageError) as exc:
        pipeline.solve_prepared_input(prepared)
    assert exc.value.stage == "SOLVING"
    pipeline.postprocess_solution.assert_not_called()

@pytest.mark.parametrize("validation_status", ["FAILED", "NOT_RUN"])
def test_pipeline_rejects_unvalidated_output(monkeypatch, prepared, validation_status):
    monkeypatch.setattr(pipeline, "solve", Mock(return_value=(complete_model(), solver_results(SolverStatus.ok, TerminationCondition.optimal))))
    monkeypatch.setattr(pipeline, "_postprocessing_scenario_view", Mock())
    monkeypatch.setattr(pipeline, "_postprocessing_parameters_view", Mock())
    monkeypatch.setattr(pipeline, "postprocess_solution", Mock(return_value=SimpleNamespace(
        solver=SimpleNamespace(is_feasible=True, is_optimal=True, objective_value=10.0),
        validation=SimpleNamespace(output_consistency=SimpleNamespace(status=validation_status)),
    )))
    monkeypatch.setattr(pipeline, "_finalise_postprocessed_output", lambda solved, **kwargs: solved)
    with pytest.raises(pipeline.PipelineStageError):
        pipeline.solve_prepared_input(prepared)

def test_missing_required_component_is_rejected():
    model = complete_model()
    model.del_component(model.sigma)
    assert pipeline._model_has_loaded_values(model) is False

def test_successful_loading_is_rechecked_and_accepted(monkeypatch):
    model = small_model()

    def load_values(results):
        model.alpha["S1"].set_value(1)
        model.a["S1"].set_value(10)
        model.l[0].set_value(20)

    monkeypatch.setattr(model.solutions, "load_from", load_values)
    pipeline._ensure_feasible_solution_loaded(
        model, solver_results(SolverStatus.ok, TerminationCondition.feasible)
    )
    assert pipeline._model_has_loaded_values(model) is True

@pytest.mark.parametrize("termination", [TerminationCondition.optimal, TerminationCondition.feasible])
def test_solve_loads_acceptable_result(monkeypatch, termination):
    model = small_model()
    load = Mock()
    monkeypatch.setattr(model.solutions, "load_from", load)
    solver = Mock()
    solver.available.return_value = True
    results = solver_results(SolverStatus.ok, termination)
    solver.solve.return_value = results
    monkeypatch.setattr(model_module, "build_model", lambda p: model)
    monkeypatch.setattr(model_module.pyo, "SolverFactory", lambda name: solver)
    returned_model, returned_results = model_module.solve(object())
    assert returned_model is model
    assert returned_results is results
    load.assert_called_once_with(results)

@pytest.mark.parametrize("termination", [TerminationCondition.optimal, TerminationCondition.feasible])
def test_pipeline_accepts_valid_output(monkeypatch, prepared, termination):
    monkeypatch.setattr(pipeline, "solve", Mock(return_value=(complete_model(), solver_results(SolverStatus.ok, termination))))
    monkeypatch.setattr(pipeline, "_postprocessing_scenario_view", Mock())
    monkeypatch.setattr(pipeline, "_postprocessing_parameters_view", Mock())
    solved = SimpleNamespace(
        solver=SimpleNamespace(is_feasible=True, is_optimal=termination == TerminationCondition.optimal, objective_value=10.0),
        validation=SimpleNamespace(output_consistency=SimpleNamespace(status="PASSED")),
    )
    monkeypatch.setattr(pipeline, "postprocess_solution", Mock(return_value=solved))
    monkeypatch.setattr(pipeline, "_finalise_postprocessed_output", lambda solved, **kwargs: solved)
    assert pipeline.solve_prepared_input(prepared) is solved

def test_solver_execution_exception_propagates_without_loading(monkeypatch):
    model = small_model()
    load = Mock()
    monkeypatch.setattr(model.solutions, "load_from", load)
    solver = Mock()
    solver.available.return_value = True
    solver.solve.side_effect = RuntimeError("HiGHS execution failed")
    monkeypatch.setattr(model_module, "build_model", lambda p: model)
    monkeypatch.setattr(model_module.pyo, "SolverFactory", lambda name: solver)

    with pytest.raises(RuntimeError, match="HiGHS execution failed"):
        model_module.solve(object())

    load.assert_not_called()
    assert all(v.value is None for v in model.component_data_objects(pyo.Var))

@pytest.mark.parametrize("status", [
    SolverStatus.ok, SolverStatus.warning, SolverStatus.error
])
def test_pipeline_returns_infeasible_output(monkeypatch, prepared, status):
    model = small_model()
    load = Mock()
    monkeypatch.setattr(model.solutions, "load_from", load)
    results = solver_results(status, TerminationCondition.infeasible)
    monkeypatch.setattr(pipeline, "solve", Mock(return_value=(model, results)))
    monkeypatch.setattr(pipeline, "_postprocessing_scenario_view", Mock())
    monkeypatch.setattr(pipeline, "_postprocessing_parameters_view", Mock())

    solved = SimpleNamespace(
        solver=SimpleNamespace(
            status="infeasible", is_feasible=False,
            is_optimal=False, objective_value=None
        ),
        validation=SimpleNamespace(
            output_consistency=SimpleNamespace(status="NOT_RUN")
        )
    )

    monkeypatch.setattr(pipeline, "postprocess_solution", Mock(return_value=solved))
    monkeypatch.setattr(pipeline, "_finalise_postprocessed_output",
                        lambda solved, **kwargs: solved)

    assert pipeline.solve_prepared_input(prepared) is solved
    pipeline.postprocess_solution.assert_called_once()
    load.assert_not_called()