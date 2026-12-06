"""
Offline tests: the parts of the runner that do not need Ollama.

These check what the model is given (facts), what is sent (request), and how
its answer is checked (schema). Calls to a real Ollama are tested in
test_real_ollama.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import serve_local_llm as sll

FIXTURES = Path(__file__).resolve().parents[1] / "milp_output_agreement" / "fixtures"
FEASIBLE = json.loads((FIXTURES / "feasible.json").read_text(encoding="utf-8"))
INFEASIBLE = json.loads((FIXTURES / "infeasible.json").read_text(encoding="utf-8"))
SCHEMA = json.loads(sll.SCHEMA_PATH.read_text(encoding="utf-8"))

GOOD_REPORT = {
    "headline": "The model found an optimal blend that meets all 1200.0 ML/day of demand.",
    "summary": "All three sources are used and the plant runs at 71.43% of capacity.",
    "key_figures": [
        {"label": "Total cost", "value": 533000.0, "unit": "cost units", "fact_path": "summary.costs.total_cost"}
    ],
    "caveats": ["Costs have no currency in the model output."],
}


# ---- facts ----------------------------------------------------------------

def test_valid_facts_keep_ids_with_figures():
    facts = sll.build_facts(FEASIBLE)
    assert facts["mode"] == "VALID"
    assert facts["summary"]["costs"]["total_cost"] == 533000.0
    by_id = {s["source_id"]: s for s in facts["sources"]}
    assert by_id["225103"]["withdrawal_ml_per_day"] == 700.0
    assert by_id["225103"]["blend_ratio_percent"] == 58.33
    assert "blend_ratio" not in by_id["225103"]
    assert by_id["233217"]["utilisation_percent"] == 29.41


def test_valid_facts_leave_out_evidence_and_internal_fields():
    text = json.dumps(sll.build_facts(FEASIBLE))
    for field in ("unit_cost_rank", "model_value", "reconstructed_total_cost", "warnings", "schema_version"):
        assert field not in text


def test_ph_model_limits_are_not_passed_but_identity_limits_are():
    params = sll.build_facts(FEASIBLE)["quality"]["plant_inflow"][0]["parameters"]
    by_id = {p["parameter_id"].lower(): p for p in params}
    assert "model_max" not in by_id["ph"]
    assert "model_max" in by_id["turbidity"]


def test_no_solution_facts_have_no_figures_beyond_demand():
    facts = sll.build_facts(INFEASIBLE)
    assert facts["mode"] == "NO_SOLUTION"
    assert facts["summary"] == {"total_demand_ml_per_day": 1200.0}
    assert all(set(s) == {"source_id"} for s in facts["sources"])
    assert "flows" not in facts and "quality" not in facts


# ---- request ----------------------------------------------------------------

def test_request_uses_the_native_format_field_with_the_schema():
    body = sll.build_request(sll.build_facts(FEASIBLE), SCHEMA, sll.DEFAULT_SETTINGS)
    assert body["format"] == SCHEMA
    assert body["stream"] is False
    assert body["model"] == sll.DEFAULT_SETTINGS["model"]
    assert body["messages"][0]["role"] == "system"
    assert '"total_cost": 533000.0' in body["messages"][1]["content"]
    assert json.dumps(SCHEMA) in body["messages"][1]["content"]


def test_temperature_and_seed_can_be_changed_from_the_command_line(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(sll, "run", lambda paths, runs, settings, out_dir: seen.update(settings) or tmp_path / "r.json")
    sll.main([str(FIXTURES / "feasible.json"), "--temperature", "0.7", "--seed", "42"])
    assert seen["options"]["temperature"] == 0.7 and seen["options"]["seed"] == 42
    assert sll.DEFAULT_SETTINGS["options"]["temperature"] == 0.7  # defaults untouched


def test_defaults_follow_qwens_sampling_advice_not_greedy_decoding():
    options = sll.DEFAULT_SETTINGS["options"]
    assert (options["temperature"], options["top_p"], options["top_k"], options["min_p"]) == (0.7, 0.8, 20, 0.0)
    assert options["num_predict"] >= 1024


# ---- checking the model's answer ------------------------------------------------

def test_a_good_report_matches_the_schema():
    assert sll.schema_errors(GOOD_REPORT, SCHEMA) == []


@pytest.mark.parametrize(
    "report, expected",
    [
        ({**GOOD_REPORT, "extra": 1}, "unexpected 'extra'"),
        ({k: v for k, v in GOOD_REPORT.items() if k != "caveats"}, "missing 'caveats'"),
        ({**GOOD_REPORT, "key_figures": [{**GOOD_REPORT["key_figures"][0], "value": "533000"}]}, "expected number"),
        ({**GOOD_REPORT, "key_figures": GOOD_REPORT["key_figures"] * 7}, "at most 6 allowed"),
        ({**GOOD_REPORT, "summary": "word " * 400}, "at most 900 allowed"),
    ],
)
def test_schema_problems_are_reported(report, expected):
    assert any(expected in e for e in sll.schema_errors(report, SCHEMA))


def test_the_schema_itself_limits_key_figures_to_six():
    assert SCHEMA["properties"]["key_figures"]["maxItems"] == 6


def test_cli_returns_1_with_a_clear_message_when_ollama_is_not_running(tmp_path, capsys):
    code = sll.main([str(FIXTURES / "feasible.json"), "--base-url", "http://127.0.0.1:9", "--out-dir", str(tmp_path)])
    assert code == 1
    assert "Is the Ollama app running" in capsys.readouterr().err
