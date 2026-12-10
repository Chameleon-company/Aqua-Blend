# Task 48: LLM-generated text verification

## Objective

Verify numerical claims in LLM-generated reports against authoritative MILP outputs and scenario inputs.

The verifier aims to prevent incorrect, invented or misleading numerical figures from being presented to water operators.

## Dependencies

* Task 45: MILP output agreement (PR #54)
* Task 46: Local open-source LLM (PR #57)
* Task 38: Explanation template fallback (PR #56), recommended for handling rejected reports.

The verifier reuses the existing presentation gate and structured report schema rather than duplicating their logic.

No live Ollama server is required for verification or testing.

## Implementation

* `verify\_text.py`: Numerical and report verification.
* `test\_verify\_text.py`: Automated regression tests.
* `README.md`: Usage instructions and technical documentation.

## Verification rules

The verifier checks:

* Numerical values against their authoritative fact paths.
* Source, plant and demand zone associations.
* Measurement units using case-sensitive comparison.
* Recognised labels and numerical context.
* Supported scenario input parameters.
* Numerical claims in headlines, summaries and caveats.
* Plural numerical words, such as hundreds, thousands and millions.
* Supported detection of quantity claims without explicit numbers, such as all, every and full capacity.
* Report schema and maximum key figure count.
* MILP presentation restrictions.

Detected numerical or quantity claims that do not match supported canonical statements are rejected rather than accepted through approximate matching.

## Running the verifier

From the AI directory:

```bash
python text\_verification/verify\_text.py --report report.json --output milp\_output.json --scenario scenario.json
```

Replace the filenames with the corresponding input paths.

The verifier returns a JSON result containing:

* `valid`: Overall verification status.
* `mode`: MILP presentation mode.
* `issues`: Detected verification failures.
* `figures`: Individual numerical verification results.

Exit code 0 indicates successful verification.
Exit code 1 indicates verification failure.

## Example

For the base test scenario, with the corresponding supported labels, units and fact paths:

* Total cost of 533000 cost units is accepted.
* Total cost of 534000 cost units is rejected.
* Source 225103 withdrawal of 700 ML/day is accepted.
* Source 225103 withdrawal of 300 ML/day is rejected.

A number belonging to another source or metric is not accepted simply because it exists elsewhere in the output.

## Automated testing

From the AI directory:

```bash
python -m pytest text\_verification -q
```

Combined regression testing:

```bash
python -m pytest text\_verification local\_llm explanation\_template milp\_output\_agreement -q
```

## Test results

\### Peer review corrections – 10 December 2026



\- Extended detection of plural numerical words.

\- Added detection of implicit quantity claims.

\- Added four regression tests based on peer review feedback.

\- Corrected README Markdown formatting.



Task 48 tests: 24 passed in 0.19 seconds.



Combined regression tests: 78 passed in 8.84 seconds.



All tests passed using the locally restored dependency versions.



Initial testing on 3 December 2026 using Windows and Python 3.12.4:

|Component|Tests passed|
|-|-:|
|Task 45 - MILP output agreement|18|
|Task 38 - Explanation template|21|
|Task 46 - Local LLM|15|
|Task 48 - Text verification|20|
|Total|74|

Task 48 tests: 20 passed in 0.16 seconds.

Combined regression tests: 74 passed in 8.81 seconds.

### Peer review updates - 10 December 2026

Following Mukesh's review, four regression cases were added to cover unsupported plural numerical words and quantity claims without explicit numbers.

Task 48 tests: **24 passed in 0.19 seconds**.

Updated combined regression testing is pending. The expected total with the original dependency versions is 78 tests.

## Known limitations

* Narrative verification uses controlled sentence matching, not unrestricted natural-language understanding.
* Valid alternative wording and unsupported quantity claims may be rejected even when factually correct.
* Not every possible numerical expression, quantity claim or MILP field is currently supported; some unsupported claims may escape detection.
* Reports without detected numerical or quantity claims are not automatically rejected solely because the mode is INVALID\_OUTPUT.
* Scenario inputs must correspond to the actual MILP run. Matching scenario IDs alone cannot establish provenance.
* Testing uses the available deterministic fixtures.
* Live LLM-generated reports require further testing.
* Automatic invocation of the fallback template is outside the current implementation.

Rejected reports should be routed to the fallback template or manual review by the calling application.

## Integration status

Dependency files were temporarily restored for local development and regression testing.

Only Task 48 files will be included in this contribution. Final integration requires the relevant dependency PRs to be merged and regression tests to be repeated.
