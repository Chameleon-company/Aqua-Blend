# LLM performance report

Measures how long the local LLM takes to give a short answer about a MILP result, and records the model, its version and every setting with the timings.

It uses the same model, connection and facts as the local LLM runner in `AI/local_llm` (Qwen3-4B-Instruct-2507 in Ollama). The difference is the question: instead of a full report, the model answers one short question, "In one sentence, what is the result of this run?", and the answer must match a one-field JSON schema (`answer`, at most 250 characters).

## What it measures

For each MILP output file, the script:

1. Unloads the model, so the first call is a **cold** start (the model has to be loaded into memory).
2. Makes one cold call, then several **warm** calls (5 by default) with the model already loaded.
3. Records, for every call: total time, model load time, time spent reading the prompt, time spent writing the answer, prompt and answer token counts, tokens per second, the answer, and whether it matched the schema.

The cold call shows the worst case, for example the first question after the app starts. The warm calls show the usual case. On warm calls Ollama reuses the prompt it has already read, so the prompt token count stays the same but reading it takes almost no time.

## Running it

Ollama must be running and the model pulled (see `AI/local_llm/README.md`).

```
cd AI/llm_performance
python measure_latency.py
```

By default it uses `feasible.json` and `infeasible.json` from `AI/milp_output_agreement/fixtures`, with 1 cold and 5 warm calls each. To use other files or fewer calls:

```
python measure_latency.py ../milp_output_agreement/fixtures/feasible.json --warm-calls 3
```

Each call prints one line. Two files are saved to `results/`:

- `latency_<date>-<time>.json`: every call with all its timings, plus the model details (name, digest, family, size, quantisation, Ollama version), the settings and the machine
- `latency_<date>-<time>.md`: the performance report, with tables for the model, settings, machine and latency (median, with min to max), and the answers given

## Settings

The same as `AI/local_llm`, except `num_predict` is 128, because a one-sentence answer needs far fewer tokens than a full report. The full list is written into every report.

## Results

Measured on 17 December 2026 on a MacBook Pro with an Intel Core i7-8557U (1.70 GHz), 8 GB RAM and macOS 15.7, using Ollama 0.40.21. The model runs on the CPU only. The full report is in `results/latency_20261217-212208.md`, and every call is in the matching `.json` file.

| Input | Cold (model loading) | Warm (median, min to max) |
|---|---|---|
| Feasible run | 56.7 s | 8.3 s (7.5 to 9.3 s) |
| No solution | 23.7 s | 1.6 s (1.5 to 1.6 s) |

All 12 answers matched the schema. The feasible answers gave the right demand (1200.0 ML/day), total cost (533000.0, no currency), number of sources and active plant. The no-solution answer was "no valid solution was found", with no figures and no guess at the reason.

What the numbers show:

- **Cold calls are slow because of loading and reading the prompt, not writing the answer.** For the feasible run, loading the model took 10.2 s and reading the 1410-token prompt took 38.5 s; writing the 45-token answer took 7.9 s.
- **Warm calls are almost all writing time.** Ollama reuses the prompt it has already read, so reading it drops to about 0.2 s, and the total is close to the answer length divided by the writing speed (about 5.7 tokens per second for the feasible run).
- **The length of the answer decides the warm latency.** A one-sentence answer (about 46 tokens) takes about 8 s, while a full report from `AI/local_llm` (about 500 to 650 tokens) took about 100 to 150 s on the same laptop.
- **A smaller prompt makes the cold start faster.** The no-solution facts are much shorter (318 prompt tokens), so its cold call took 23.7 s instead of 56.7 s.

On this laptop, a short answer is fast enough to show in the app once the model is loaded, but the first question after the model loads takes up to a minute. Keeping the model loaded (`keep_alive`) avoids that wait. A machine with a supported GPU, such as an Apple silicon Mac, should be several times faster.

## Tests

```
cd AI
python -m pytest llm_performance -q
```

`test_measure_latency.py` has 6 tests and does not need Ollama. They check the request sent to Ollama, that answers are checked against the schema, the median, min and max in the summary, and that the report includes the model, version, settings and timings.
