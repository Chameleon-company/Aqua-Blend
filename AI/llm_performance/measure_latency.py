"""
LLM performance report: latency for a short answer.

Asks the local LLM from AI/local_llm (Qwen3-4B-Instruct-2507 in Ollama) one
short question about a MILP output, several times, and measures how long each
answer takes. The first call for each file starts with the model unloaded
(cold); the rest reuse the loaded model (warm). The model, its version and
every setting are recorded with the timings.

Writes two files to results/:
    latency_<date>-<time>.json   every call, with all timings
    latency_<date>-<time>.md     the performance report (tables)

Usage (from AI/llm_performance):
    python measure_latency.py
    python measure_latency.py ../milp_output_agreement/fixtures/feasible.json --warm-calls 3
"""

from __future__ import annotations

import argparse
import copy
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "local_llm"))

# Reuse the Task 46 runner: same facts, connection, model details and timings.
from serve_local_llm import (  # noqa: E402
    DEFAULT_SETTINGS,
    OllamaError,
    _request,
    build_facts,
    describe_model,
    machine_info,
    schema_errors,
    timings_from,
)

FIXTURES = HERE.parent / "milp_output_agreement" / "fixtures"
DEFAULT_INPUTS = [FIXTURES / "feasible.json", FIXTURES / "infeasible.json"]
PROMPT_VERSION = "aquablend-short-answer-v0.1"
QUESTION = "In one sentence, what is the result of this run?"

# A short answer only needs a short output budget.
SETTINGS: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
SETTINGS["options"]["num_predict"] = 128

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string", "maxLength": 250}},
    "required": ["answer"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You answer one short question about one run of the AquaBlend water-blending optimisation model.

You are given FACTS as JSON. Rules:
1. Use only the FACTS. Copy numbers exactly as written. Do not calculate or round.
2. If mode is NO_SOLUTION, say no valid solution was found and give no cost or flow figures. Do not guess why.
3. If mode is INVALID_OUTPUT, say the result failed its checks and should not be used.
4. Costs have no currency. Write volumes as ML/day.
5. Answer in one plain sentence of at most 30 words.
Answer with JSON only."""


# --------------------------------------------------------------------------
# One short-answer call
# --------------------------------------------------------------------------


def build_request(facts: dict, settings: dict) -> dict:
    return {
        "model": settings["model"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "FACTS:\n" + json.dumps(facts, indent=1) + "\n\nQUESTION: " + QUESTION,
            },
        ],
        "format": ANSWER_SCHEMA,
        "stream": False,
        "options": dict(settings["options"]),
        "keep_alive": settings["keep_alive"],
    }


def ask(facts: dict, settings: dict) -> dict:
    """One measured call. Returns the timings, the answer and whether it is valid."""
    payload = build_request(facts, settings)
    started = time.perf_counter()
    response = _request(settings["base_url"], "/api/chat", payload, settings["timeout_seconds"])
    wall = time.perf_counter() - started

    content = (response.get("message") or {}).get("content", "")
    try:
        answer = json.loads(content)
        errors = schema_errors(answer, ANSWER_SCHEMA)
    except json.JSONDecodeError as exc:
        answer, errors = None, [f"not JSON: {exc}"]
    return {
        "timings": timings_from(response, wall),
        "answer": (answer or {}).get("answer"),
        "valid": not errors,
        "errors": errors,
    }


def unload_model(settings: dict, wait_seconds: float = 30) -> None:
    """Unload the model so the next call is a cold start."""
    base, model = settings["base_url"], settings["model"]
    _request(base, "/api/generate", {"model": model, "keep_alive": 0}, 60)
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        loaded = _request(base, "/api/ps", None, 30).get("models", [])
        if not any(m.get("name") == model or m.get("model") == model for m in loaded):
            return
        time.sleep(1)
    raise OllamaError(f"{model} was still loaded after {wait_seconds:.0f} s, so a cold start cannot be measured.")


# --------------------------------------------------------------------------
# Summary and report
# --------------------------------------------------------------------------

_SUMMARY_FIELDS = (
    "wall_clock_ms", "load_ms", "prompt_tokens", "prompt_eval_ms",
    "output_tokens", "generation_ms", "output_tokens_per_second",
)


def summarise(calls: list[dict]) -> dict:
    """Median, min and max of each timing, over the given calls."""
    summary: dict[str, Any] = {"calls": len(calls)}
    for field in _SUMMARY_FIELDS:
        values = [c["timings"][field] for c in calls if c["timings"].get(field) is not None]
        if values:
            summary[field] = {
                "median": round(statistics.median(values), 1),
                "min": min(values),
                "max": max(values),
            }
    return summary


def _s(ms: float | None) -> str:
    return "-" if ms is None else f"{ms / 1000:.1f} s"


def markdown_report(record: dict) -> str:
    info, settings, machine = record["model_info"], record["settings"], record["machine"]
    lines = [
        "# LLM performance report: short answer",
        "",
        f"Measured {record['created_at']} with `measure_latency.py` (prompt {record['prompt_version']}).",
        f'Question asked: "{record["question"]}"',
        "",
        "## Model",
        "",
        "| | |",
        "|---|---|",
        f"| Model | `{info.get('model')}` |",
        f"| Family / size / quantisation | {info.get('family')} / {info.get('parameter_size')} / {info.get('quantization_level')} |",
        f"| Digest | `{info.get('digest')}` |",
        f"| Ollama version | {info.get('ollama_version')} |",
        "",
        "## Settings",
        "",
        "| Setting | Value |",
        "|---|---|",
    ]
    for key, value in settings["options"].items():
        lines.append(f"| {key} | {value} |")
    lines += [
        f"| keep_alive | {settings['keep_alive']} |",
        "",
        "## Machine",
        "",
        f"{machine.get('cpu') or machine.get('machine')}, "
        f"{round(int(machine['memory_bytes']) / 2**30) if machine.get('memory_bytes') else '?'} GB RAM, "
        f"{machine.get('os')}, Python {machine.get('python')}",
        "",
        "## Latency (median, with min to max)",
        "",
        "| Input | Start | Calls | Total time | Model load | Reading the prompt | Writing the answer | Prompt tokens | Answer tokens | Tokens/s |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for case in record["cases"]:
        for start in ("cold", "warm"):
            s = case["summary"][start]
            if not s["calls"]:
                continue

            def cell(field: str, s: dict = s) -> str:
                v = s.get(field)
                if not v:
                    return "-"
                if _s(v["min"]) == _s(v["max"]):
                    return _s(v["median"])
                return f"{_s(v['median'])} ({_s(v['min'])} to {_s(v['max'])})"

            def med(field: str, s: dict = s) -> str:
                return f"{s[field]['median']:g}" if s.get(field) else "-"

            lines.append(
                f"| {case['input']} | {start} | {s['calls']} | {cell('wall_clock_ms')} | {cell('load_ms')} | "
                f"{cell('prompt_eval_ms')} | {cell('generation_ms')} | {med('prompt_tokens')} | "
                f"{med('output_tokens')} | {med('output_tokens_per_second')} |"
            )
    lines += ["", "## Answers", ""]
    for case in record["cases"]:
        valid = sum(c["valid"] for c in case["calls"])
        lines.append(f"**{case['input']}** ({case['mode']}): {valid} of {len(case['calls'])} answers matched the schema.")
        lines.append("")
        for text in dict.fromkeys(c["answer"] for c in case["calls"] if c["answer"]):
            lines.append(f"> {text}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# --------------------------------------------------------------------------
# A full measurement
# --------------------------------------------------------------------------


def measure(input_paths: list[Path], warm_calls: int, settings: dict, out_dir: Path) -> tuple[Path, Path]:
    record: dict[str, Any] = {
        "run_type": "AquaBlend LLM short-answer latency",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt_version": PROMPT_VERSION,
        "question": QUESTION,
        "settings": settings,
        "model_info": describe_model(settings),
        "machine": machine_info(),
        "cases": [],
    }
    for path in input_paths:
        facts = build_facts(json.loads(Path(path).read_text(encoding="utf-8")))
        unload_model(settings)
        calls = []
        for i in range(1 + warm_calls):
            call = {"call": i + 1, "start": "cold" if i == 0 else "warm", **ask(facts, settings)}
            calls.append(call)
            t = call["timings"]
            print(
                f"{Path(path).name} call {i + 1} ({call['start']}): {t['wall_clock_ms'] / 1000:.1f} s, "
                f"{t['output_tokens']} tokens, valid={call['valid']}"
            )
        record["cases"].append({
            "input": Path(path).name,
            "mode": facts["mode"],
            "calls": calls,
            "summary": {
                start: summarise([c for c in calls if c["start"] == start]) for start in ("cold", "warm")
            },
        })

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = out_dir / f"latency_{stamp}.json"
    md_path = out_dir / f"latency_{stamp}.md"
    json_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    md_path.write_text(markdown_report(record), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0].strip())
    parser.add_argument("inputs", nargs="*", default=[str(p) for p in DEFAULT_INPUTS], help="MILP output JSON file(s)")
    parser.add_argument("--warm-calls", type=int, default=5, help="calls after the cold one, per file")
    parser.add_argument("--out-dir", default=str(HERE / "results"))
    args = parser.parse_args(argv)
    if args.warm_calls < 1:
        parser.error("--warm-calls must be at least 1")

    try:
        json_path, md_path = measure([Path(p) for p in args.inputs], args.warm_calls, SETTINGS, Path(args.out_dir))
    except OllamaError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Saved: {json_path}\nSaved: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
