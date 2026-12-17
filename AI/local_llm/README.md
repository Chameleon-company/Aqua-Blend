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

The system prompt in `serve_local_llm.py` sets the rules for the wording:

- no currency, and never "because it is cheapest"
- quality figures describe the water entering the plant, before treatment
- volumes are written as "ML/day" (megalitres per day)
- something is only called fully used or at capacity if its utilisation is 100% or a binding-constraint sentence says so
- no guessing at reasons the facts do not give, including why there is no solution
- caveats that apply to the result, such as costs having no currency

## What the model must return: `report_schema.json`

`report_schema.json` is the shape of the report. It is used twice: it is passed to Ollama's `format` field, which forces the model's output to match it, and the runner checks the answer against it again and records any errors as `schema_valid` and `schema_errors`. Each field has a short `description` in the file.

| Field | Role | Limit |
|---|---|---|
| `headline` | One sentence stating the result, shown first like a title | 200 characters |
| `summary` | Two to four plain sentences for a water operator | 900 characters |
| `key_figures[]` | The important numbers, each with `label`, `value`, `unit` and `fact_path` | 6 items |
| `caveats[]` | Limits the reader should know about | 5 items, 200 characters each |

`maxItems` is the most items a list may have, and `maxLength` is the most characters a text may have. They keep the report short and stop the model from rambling or repeating itself until it runs out of tokens. Six key figures is enough for cost, demand, delivery and the main sources while keeping the list easy to read.

`fact_path` says where each key figure's value is in the facts, for example `sources[source_id=225103].withdrawal_ml_per_day`, so a separate check can compare every number with the MILP output. This runner does not check the numbers itself.

## Settings

| Setting | Default | Notes |
|---|---|---|
| model | `qwen3:4b-instruct-2507-q4_K_M` | About 2.5 GB |
| temperature | 0.7 | Qwen's recommended value for this model. Change with `--temperature` |
| top_p | 0.8 | Qwen's recommended value |
| top_k | 20 | Qwen's recommended value |
| min_p | 0.0 | Qwen's recommended value |
| seed | 0 | Fixed, so a call can be repeated. Change with `--seed` |
| num_ctx | 8192 | Fits the facts and prompt; set explicitly because Ollama's default depends on the version |
| num_predict | 1024 | Caps run time; a normal report uses far fewer tokens |
| keep_alive | 5m | Keeps the model loaded between calls |
| timeout | 600 s | A first call on a CPU-only laptop can take over three minutes |

Do not set temperature to 0 for this model. Qwen advises against greedy decoding for Qwen3-Instruct-2507 because it can repeat endlessly; with the JSON schema this shows up as output cut off at `num_predict`. For more varied wording, raise the temperature or change the seed.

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
python serve_local_llm.py ../milp_output_agreement/fixtures/feasible.json ../milp_output_agreement/fixtures/infeasible.json
```

Each file gets one call. Each call prints one line with its total time, model load time, output tokens, tokens per second and whether the output matched the schema. The first call is usually slower because it loads the model into memory. To compare repeated calls, run the script again.

The full record is saved to `runs/run_<date>-<time>.json`:

- `model_info`: Ollama version, model name, digest, size, family, parameter size, quantisation
- `settings`: every option sent to Ollama
- `machine`: OS, chip, memory and Python version
- per file: the facts sent, the raw model output, the parsed report, `schema_valid` with any errors, and timings (wall clock, Ollama's total, load, prompt and generation time, token counts, output tokens per second)

## Tests

```
cd AI
python -m pytest local_llm -q
```

`test_serve_local_llm.py` has 11 tests and does not need Ollama. They check what the model is given, what is sent to Ollama, and that the schema check catches missing or extra fields, wrong types, too many key figures and text that is too long.

## Measured speed

Measured on 6 December 2026 on a MacBook Pro with an Intel Core i7-8557U (1.70 GHz), 8 GB RAM and macOS 15.7, using Ollama 0.40.21. The model runs on the CPU only.

| Input | Time per call |
|---|---|
| Feasible, first call (model loading) | 160 s |
| Feasible, model already loaded | about 103 s |
| No solution | 34 to 49 s |

The model writes about 5 to 6 tokens per second on this machine. A machine with a supported GPU, such as an Apple silicon Mac, should be several times faster.
