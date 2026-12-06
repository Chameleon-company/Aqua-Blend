# Local LLM report runner

Runs Qwen3-4B-Instruct-2507 (Apache 2.0) locally in Ollama, gives it one MILP output, and asks for a short report that must follow a JSON schema. Every call records the model, its version and settings, and how long it took.

It uses Ollama's own `/api/chat` endpoint, because the `format` field there takes a JSON schema and constrains the model's output to it. The model writes the report itself from the MILP output; there is no template behind it.

## What the model sees

`build_facts()` applies the presentation rules in `AI/milp_output_agreement` before anything reaches the model:

1. The gate mode is decided first (`VALID`, `NO_SOLUTION` or `INVALID_OUTPUT`).
2. Only fields marked `present` for that mode are kept. Evidence-only, technical and internal fields are dropped.
3. Each source, plant, zone, flow and quality record keeps its ID next to its figures, so the model cannot attach a number to the wrong source.
4. `blend_ratio` is turned into `blend_ratio_percent`, and floats are rounded to 2 decimals, so the model never has to calculate or round.

For a run with no solution this leaves only the scenario ID, the solver status, total demand and the IDs. Zero-filled costs and flows never reach the model.

The system prompt in `serve_local_llm.py` also tells the model what it must never say: no currency, no "because it is cheapest", and quality figures describe the water entering the plant, before treatment.

## What the model must return

`report_schema.json`:

| Field | Meaning |
|---|---|
| `headline` | One sentence on the result |
| `summary` | Two to four sentences for a water operator |
| `key_figures[]` | At most six figures, each with `label`, `value`, `unit` and `fact_path` (where the value is in the facts) |
| `caveats[]` | Limits that apply to this result |

`fact_path` lets a separate check compare every number with the facts. This runner only checks that the output is valid JSON that matches the schema, including the six-figure limit.

## Settings

| Setting | Default | Notes |
|---|---|---|
| model | `qwen3:4b-instruct-2507-q4_K_M` | About 2.5 GB |
| temperature | 0.0 | Same answer every time. Use `--temperature` for more varied wording |
| top_p | 1.0 | |
| seed | 0 | Use `--seed` to change it |
| num_ctx | 8192 | Fits the facts and prompt; set explicitly because Ollama's default depends on the version |
| num_predict | 512 | A short answer; caps run time |
| keep_alive | 5m | Keeps the model loaded between calls so warm latency can be measured |
| timeout | 180 s | A cold load can take well over 30 s |

## Setting up Ollama (macOS)

1. Download Ollama from https://ollama.com/download, move it to Applications and open it. A llama icon appears in the menu bar.
2. In Terminal, check it is running and pull the model:

   ```
   ollama --version
   ollama pull qwen3:4b-instruct-2507-q4_K_M
   ollama list
   ```

   `ollama list` should show `qwen3:4b-instruct-2507-q4_K_M`.

## Running it

```
cd AI/local_llm
python serve_local_llm.py ../milp_output_agreement/fixtures/feasible.json ../milp_output_agreement/fixtures/infeasible.json --runs 3
```

Each call prints one line with its total time, model load time, output tokens, tokens per second and whether the output matched the schema. The first call is usually slower because it loads the model into memory; later calls show warm latency.

The full record is saved to `runs/run_<date>-<time>.json`:

- `model_info`: Ollama version, model name, digest, size, family, parameter size, quantisation
- `settings`: every option sent to Ollama
- `machine`: OS, chip, memory and Python version
- per call: the facts sent, the raw model output, the parsed report, `schema_valid` with any errors, and timings (wall clock, Ollama's total, load, prompt and generation time, token counts, output tokens per second)

## Tests

```
cd AI
python -m pytest local_llm -q
```

- `test_serve_local_llm.py` (13 tests, no Ollama needed): what the model is given, what is sent to Ollama, the `--temperature` and `--seed` options, schema checks including the six-figure limit, and the error when Ollama is not running.
- `test_real_ollama.py` (4 tests): call the real model in Ollama. They check the recorded model details, that a feasible run returns a schema-valid report with timings, that a run with no solution reports no cost or flow figures, and that a missing model gives an `ollama pull` hint. They are skipped, with the reason shown, when Ollama is not running or the model is not pulled.

## Results

Measured with `--runs 3` on both fixtures.

| Item | Value |
|---|---|
| Machine | |
| Ollama version | |
| Model digest | |
| Feasible: first call, cold (s) | |
| Feasible: warm calls (s) | |
| No solution: warm calls (s) | |
| Output tokens per second | |
| Schema-valid outputs | |
