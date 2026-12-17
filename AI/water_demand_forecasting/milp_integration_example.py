"""Run one forecast date through AquaBlend.
Run AI/water_demand_forecasting/forecast.py first, then milp_integration_example.py
The default is a one-day forecast for 2019-01-01. Use --horizon for the extension.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
import sys
import tempfile
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from src.contracts.solved_data import SolvedScenario

ROOT = Path(__file__).resolve().parent


def read_forecast(
    path: Path, target_date: date, horizon: int = 1, experiment: str | None = None,
) -> float:
    # Read demand_ML_per_day from the matching forecast row.
    experiment = experiment or ("one_day" if horizon == 1 else "extension")
    with path.open(newline="", encoding="utf-8") as file:
        matches = [
            row for row in csv.DictReader(file)
            if row["target_date"] == target_date.isoformat()
            and int(row["horizon_days"]) == horizon
            and row["experiment"] == experiment
        ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one forecast for {target_date}, h={horizon}, "
            f"experiment={experiment}; found {len(matches)}."
        )
    return float(matches[0]["demand_ML_per_day"])

def run_integration(
    repo: Path, predictions: Path, scenario_path: Path, target_date: date,
    horizon: int = 1, experiment: str | None = None,
) -> SolvedScenario:
    # Pass forecast demand into the project pipeline and return its native result.
    demand = read_forecast(predictions, target_date, horizon, experiment)
    scenario_json = json.loads(scenario_path.read_text(encoding="utf-8"))
    if scenario_json["data_source"]["type"] != "inline":
        raise ValueError("This example requires inline source rows and makes no database calls.")
    
    zones = scenario_json["network"]["demand_zones"]
    if len(zones) != 1:
        raise ValueError("This aggregate-demand demonstration requires exactly one demand zone.")
    previous_demand = zones[0].get("demand_ml_per_day")
    zones[0]["demand_ml_per_day"] = demand

    scenario_json["scenario_id"] = f"forecast_smoke_{target_date}_h{horizon}"
    print(f"Using the forecast for {target_date} "
          f"(horizon: {horizon} {'day' if horizon == 1 else 'days'}).")
    print(f"Demand zone '{zones[0]['zone_id']}': replacing {previous_demand} "
          f"with forecast demand {demand:.4f} ML/day.\n")

    repo = repo.resolve()
    if not (repo / "MILP/src/model.py").is_file():
        raise FileNotFoundError("--repo must contain MILP/src/model.py.")
    sys.path.insert(0, str(repo / "MILP"))
    from pyomo.opt import SolverResults
    from src.data_loader import load_scenario
    from src.preprocessing import preprocess_scenario
    from src.model import solve
    from src.postprocessing import postprocess_solution

    with tempfile.TemporaryDirectory(prefix="aquablend_forecast_") as temp:
        path = Path(temp) / "scenario.json"
        path.write_text(json.dumps(scenario_json, allow_nan=False), encoding="utf-8")
        scenario = load_scenario(path, strict=True)
    parameters = preprocess_scenario(scenario)
    model, raw_result = solve(parameters)  # Exactly ONE optimisation solve.
    return postprocess_solution(scenario, parameters, model, cast(SolverResults, raw_result))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT.parents[1])
    parser.add_argument("--predictions", type=Path, default=ROOT / "results/demand_forecasts_for_milp.csv")
    parser.add_argument("--scenario", type=Path, default=ROOT / "data/milp_integration_example_scenario.json")
    parser.add_argument("--date", type=date.fromisoformat, default=date(2019, 1, 1))
    parser.add_argument("--horizon", type=int, default=1, help="Forecast lead time in days")
    parser.add_argument("--experiment", choices=("one_day", "extension"),
                        help="Default: one_day for horizon 1, otherwise extension")
    args = parser.parse_args()
    solved = run_integration(
        args.repo, args.predictions, args.scenario, args.date, args.horizon, args.experiment,
    )
    print(json.dumps(asdict(solved), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
