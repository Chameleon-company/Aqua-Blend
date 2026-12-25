"""Tests for measure_latency.py. They do not need Ollama."""

import json
from pathlib import Path

import pytest

import measure_latency as ml

FIXTURES = Path(__file__).resolve().parent.parent / "milp_output_agreement" / "fixtures"
FACTS = ml.build_facts(json.loads((FIXTURES / "feasible.json").read_text(encoding="utf-8")))


def fake_call(start, wall_ms, load_ms, prompt_ms, answer="The blend meets 1200.0 ML/day of demand."):
    return {
        "start": start,
        "timings": {
            "wall_clock_ms": wall_ms, "load_ms": load_ms, "prompt_tokens": 1500,
            "prompt_eval_ms": prompt_ms, "output_tokens": 30, "generation_ms": 6000.0,
            "output_tokens_per_second": 5.0,
        },
        "answer": answer,
        "valid": True,
    }


def test_request_asks_one_short_question_with_the_answer_schema():
    body = ml.build_request(FACTS, ml.SETTINGS)
    assert body["format"] == ml.ANSWER_SCHEMA
    assert body["stream"] is False
    assert body["options"]["num_predict"] == 128
    assert ml.QUESTION in body["messages"][1]["content"]
    assert '"total_cost": 533000.0' in body["messages"][1]["content"]


@pytest.mark.parametrize(
    "content, valid",
    [
        (json.dumps({"answer": "The blend meets 1200.0 ML/day of demand."}), True),
        (json.dumps({"answer": "word " * 60}), False),
        ('{"answer": "cut off', False),
    ],
)
def test_answer_is_checked_against_the_schema(monkeypatch, content, valid):
    response = {"message": {"content": content}, "eval_count": 30, "eval_duration": 6e9}
    monkeypatch.setattr(ml, "_request", lambda *args: response)
    assert ml.ask(FACTS, ml.SETTINGS)["valid"] is valid


def test_summary_gives_median_min_and_max():
    calls = [fake_call("warm", w, 20.0, 400.0) for w in (9000.0, 7000.0, 8000.0)]
    summary = ml.summarise(calls)
    assert summary["calls"] == 3
    assert summary["wall_clock_ms"] == {"median": 8000.0, "min": 7000.0, "max": 9000.0}


def test_report_records_model_version_settings_and_both_starts():
    cold, warm = [fake_call("cold", 66000.0, 10000.0, 50000.0)], [fake_call("warm", 8000.0, 20.0, 400.0)]
    record = {
        "created_at": "2026-12-17T10:00:00+00:00",
        "prompt_version": ml.PROMPT_VERSION,
        "question": ml.QUESTION,
        "settings": ml.SETTINGS,
        "model_info": {
            "model": ml.SETTINGS["model"], "family": "qwen3", "parameter_size": "4.0B",
            "quantization_level": "Q4_K_M", "digest": "abc123", "ollama_version": "0.40.21",
        },
        "machine": {"cpu": "Test CPU", "memory_bytes": str(8 * 2**30), "os": "macOS", "python": "3.12"},
        "cases": [{
            "input": "feasible.json", "mode": "VALID", "calls": cold + warm,
            "summary": {"cold": ml.summarise(cold), "warm": ml.summarise(warm)},
        }],
    }
    report = ml.markdown_report(record)
    for text in (ml.SETTINGS["model"], "abc123", "0.40.21", "Q4_K_M", "Test CPU, 8 GB RAM"):
        assert text in report
    for key, value in ml.SETTINGS["options"].items():
        assert f"| {key} | {value} |" in report
    assert "| feasible.json | cold | 1 | 66.0 s | 10.0 s | 50.0 s |" in report
    assert "| feasible.json | warm | 1 | 8.0 s |" in report
    assert "1 of 2 answers" not in report and "2 of 2 answers matched the schema" in report
