"""
Tests against a real Ollama with the real model.

They run only when Ollama is running on this machine and the model has been
pulled; otherwise they are skipped with a message saying what is missing.

    ollama pull qwen3:4b-instruct-2507-q4_K_M
    cd AI && python -m pytest local_llm -q
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import serve_local_llm as sll

FIXTURES = Path(__file__).resolve().parents[1] / "milp_output_agreement" / "fixtures"
SETTINGS = json.loads(json.dumps(sll.DEFAULT_SETTINGS))


def _skip_reason() -> str | None:
    try:
        sll.describe_model(SETTINGS)
    except sll.OllamaError as exc:
        return f"real Ollama not available: {exc}"
    return None


SKIP_REASON = _skip_reason()
pytestmark = pytest.mark.skipif(SKIP_REASON is not None, reason=SKIP_REASON or "")


def _why(result: dict) -> str:
    """Failure message with what the model actually returned."""
    return (
        f"{result['schema_errors']} | done_reason={result['timings']['done_reason']} "
        f"| output_tokens={result['timings']['output_tokens']} | ends with: ...{result['raw_content'][-300:]!r}"
    )


def _report_for(name: str) -> dict:
    output = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return sll.generate_report(sll.build_facts(output), SETTINGS)


def test_model_details_are_recorded():
    info = sll.describe_model(SETTINGS)
    assert info["ollama_version"]
    assert info["digest"]
    assert info["parameter_size"] and info["quantization_level"]


def test_feasible_run_returns_a_schema_valid_report_with_timings():
    result = _report_for("feasible.json")
    assert result["schema_valid"], _why(result)
    assert 1 <= len(result["report"]["key_figures"]) <= 6
    timings = result["timings"]
    assert timings["total_ms"] > 0 and timings["output_tokens"] > 0
    assert timings["done_reason"] == "stop"  # finished, not cut off by num_predict


def test_no_solution_run_does_not_report_cost_or_flow_figures():
    result = _report_for("infeasible.json")
    assert result["schema_valid"], _why(result)
    for figure in result["report"]["key_figures"]:
        assert "cost" not in figure["fact_path"] and "flow" not in figure["fact_path"]


def test_a_model_that_is_not_pulled_gives_a_pull_hint():
    settings = dict(SETTINGS, model="qwen3:not-a-real-tag")
    with pytest.raises(sll.OllamaError, match="ollama pull qwen3:not-a-real-tag"):
        sll.describe_model(settings)
