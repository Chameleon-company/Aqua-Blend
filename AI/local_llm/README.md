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
| temperature | 0.7 | Qwen's recommended value for this model. Change with `--temperature` |
| top_p | 0.8 | Qwen's recommended value |
| top_k | 20 | Qwen's recommended value |
| min_p | 0.0 | Qwen's recommended value |
| seed | 0 | Fixed, so a run can be repeated. Change with `--seed` |
| num_ctx | 8192 | Fits the facts and prompt; set explicitly because Ollama's default depends on the version |
| num_predict | 1024 | Caps run time; a normal report uses far fewer tokens |
| keep_alive | 5m | Keeps the model loaded between calls so warm latency can be measured |
| timeout | 180 s | A cold load can take well over 30 s |

Do not set temperature to 0 for this model. Qwen advises against greedy decoding for Qwen3-Instruct-2507 because it can repeat endlessly; with the JSON schema this shows up as output cut off at `num_predict`. The schema also caps the length of each text field.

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

- `test_serve_local_llm.py` (15 tests, no Ollama needed): what the model is given, what is sent to Ollama, the default sampling settings, the `--temperature` and `--seed` options, schema checks including text length and the six-figure limit, and the error when Ollama is not running.
- `test_real_ollama.py` (4 tests): call the real model in Ollama. They check the recorded model details, that a feasible run returns a schema-valid report with timings, that a run with no solution reports no cost or flow figures, and that a missing model gives an `ollama pull` hint. They are skipped, with the reason shown, when Ollama is not running or the model is not pulled.

## Results

Measured on 6 December 2026 with `--runs 3` on both fixtures. The full record is `runs/run_20261206-201041.json`.

| Item | Value |
|---|---|
| Machine | MacBook Pro, Intel Core i7-8557U (1.70 GHz), 8 GB RAM, macOS 15.7. No GPU use: the model runs on the CPU |
| Ollama version | 0.40.21 |
| Model | `qwen3:4b-instruct-2507-q4_K_M`, Q4_K_M, 4.0B parameters, 2.5 GB, digest `0edcdef34593` |
| Feasible: first call, cold | 160.0 s (10.7 s loading the model, 54.9 s reading the 1,933-token prompt, 94.3 s writing 469 tokens) |
| Feasible: warm calls | 103.9 s and 103.0 s (519 tokens each) |
| No solution: calls | 49.0 s, 34.2 s and 36.0 s (217 to 219 tokens) |
| Writing speed | 5.0 tokens/s (feasible), 6.1 to 6.4 tokens/s (no solution) |
| Schema-valid outputs | 6 of 6 |
| Repeatable | Yes: with seed 0, the warm repeats of each input were identical |

On a warm call more than 99% of the time is spent writing the answer. Ollama keeps the prompt from the previous call, so reading it again takes 0.2 s instead of 55 s. Speed is limited by running on an Intel CPU; a machine with a supported GPU, such as an Apple silicon Mac, should be several times faster.

### What the reports got right and wrong

Every key figure matched the value at its `fact_path`, and no report used a currency or said a source was chosen because it is cheapest. The run also showed problems that the schema cannot catch:

- **Units.** The model wrote "ml/day" (millilitres) for figures that are ML/day (megalitres), taking the unit from the field name `_ml_per_day`.
- **A false claim.** The warm feasible reports say all sources are "fully utilised", but source 233217 is at 29.41% of its maximum.
- **The no-solution summary** speculates about the cause ("a problem with the constraints or data setup"), which the facts do not give, and runs on until it reaches the 900-character limit, so it ends mid-word.
- **Caveats** were always empty.

The figures can be checked automatically through `fact_path`. The wording problems need prompt changes, such as stating the units in the facts and limiting the summary's length, followed by another measured run.
