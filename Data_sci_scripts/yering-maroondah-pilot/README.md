# Task 24 · Yering Gorge–Maroondah pilot

This pilot tests whether a blend of Yering Gorge and Maroondah water can meet the assumed demand as the turbidity limit at the plant inlet is tightened. It uses AquaBlend’s mixed-integer linear programming (MILP) model with screened Yering gauge readings and a fixed set of published Maroondah Aqueduct measurements. The simulation covers blending only and runs locally with inputs from the workbook.

## Pilot results

The run uses one set of Maroondah Aqueduct measurements throughout. Only the turbidity limit changes across the three daily tests.

| Blend turbidity limit | Optimal | Infeasible | Skipped during QC |
|---|---:|---:|---:|
| 10,000 NTU | 534 | 0 | 40 |
| 100 NTU | 534 | 0 | 40 |
| 12 NTU | 355 | 179 | 40 |

**Representative day.** The model allocated 70 ML from Yering and 30 ML from Maroondah to meet the assumed 100 ML demand. The modelled source cost was AUD 2,100 for that day (70 × AUD 15 + 30 × AUD 35).

![Representative day allocation and cost](figures/01_representative_day.png)

**Withdrawals over time.** For the 12 NTU test, the bars show average daily withdrawals within each week, using only days with an optimal solution. The strip underneath identifies individual dates when the model found no feasible blend or lacked screened inputs.

![Weekly Yering and Maroondah withdrawals with daily solver status](figures/02_daily_source_split.png)

**Effect of the turbidity limit.** Of the 574 pilot dates, 534 had both screened Yering inputs. At 12 NTU, 355 of those 534 dates had an optimal solution and 179 were infeasible. On the other 40 dates, at least one required reading was missing, so the solver was skipped at every limit. The broad reference limit in the chart is the 10,000 NTU row above.

![Feasibility across the three limits using the same source measurements](figures/03_turbidity_outcomes.png)

The three figures are from the verified notebook run. To inspect individual dates, open the generated `results_per_day.csv` for the relevant limit in your run folder.

## Team review and model version

The team supported the Yering–Maroondah pilot after the meeting presentation and agreed that the model-validation tests can move to a dedicated folder under `MILP/` after review. The paths below describe the current review package.

This simulation covers blending only. It applies quality constraints at the plant inlet. The updated T3 model includes treatment. Testing its treatment behaviour is a separate follow-up. Record the model revision and treatment settings for that run and report inlet and treated-water results separately.

## Files and placement

Place this folder at `Data_sci_scripts/yering-maroondah-pilot/` in an Aqua-Blend checkout. At the repository root, `MILP/` and `Data_sci_scripts/` are sibling folders. The model code is in `MILP/src/`.

| File | Purpose |
|---|---|
| `task24_yering_maroondah_pilot_inventory.xlsx` | Historical data, screening decisions, test assumptions and published reference |
| `excel_adapter.py` | Reads the workbook, builds scenarios, calls the repository model and plots the results |
| `AquaBlend_Fresh_Run.ipynb` | Optional Jupyter entry point for the same adapter |
| `requirements_pilot.txt` | Runtime packages for Excel, plotting and optimisation |
| `figures/` | Three plots from the verified run, displayed above |
| `.gitignore` | Excludes local results, notebook checkpoints and the virtual environment |

The runner imports the repository’s data loader, preprocessing, model, postprocessing and contracts under `MILP/src/`. Run from a checkout containing these modules. The test uses the existing model implementation and does not require a separate copy of its source files in this folder.

## Install and run

From the repository root, change to the pilot folder and create a virtual environment with Python 3.11 or 3.12.

```sh
cd Data_sci_scripts/yering-maroondah-pilot
python -m venv .venv
```

Activate it with `.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` in macOS/Linux. Then run:

```sh
python -m pip install -r requirements_pilot.txt
python excel_adapter.py --dump-template
```

The second command prints the representative scenario without solving. In the Maroondah row, check pH **7.4**, turbidity **2.8 NTU** and alkalinity **23 mg/L as CaCO₃**. The adapter defaults to the adjacent pilot inventory. To reproduce the main published-input run from the pilot folder:

```sh
python excel_adapter.py --milp-root ../../MILP --workbook task24_yering_maroondah_pilot_inventory.xlsx --run-and-plot --out my_results/published
```

The command writes to a fixed folder. Choose a new output path to retain previous runs. For Jupyter, install the optional interface with `python -m pip install jupyterlab ipykernel`, launch `python -m jupyterlab` from this folder and open the notebook in the same environment. Select **Run All** once. The notebook uses the published aqueduct measurements and saves results in a timestamped folder.

## Inputs and assumptions

| Worksheet | How it is used |
|---|---|
| Yering QC Daily | Date selects the screened gauge pH and turbidity. Of 574 dates from 7 Feb 2003 to 2 Sep 2004, 534 have both. The other 40 are skipped. The earlier daily summaries are retained in `Yering Daily Quality`. |
| Dataset B DRAFT | Source IDs identify Yering and Maroondah. The C1 cost scenario assumes AUD 15/ML for Yering, AUD 35/ML for Maroondah and Yering alkalinity of 20 mg/L as CaCO₃. |
| Maroondah Aqueduct Reference | The pilot uses the three raw-water measurements in Fan et al. (2001), Table 1, p. 4457. The sampling date is unknown. Applying these values throughout the pilot is a sensitivity assumption. [Paper](https://doi.org/10.1016/S0043-1354(01)00183-X) |
| Pilot Simulation | Assumed route limits are 70 ML/day from Yering and 60 ML/day from Maroondah. The plant limit is 120 ML/day. Synthetic zone demands are 55 and 45 ML/day. |

The representative day uses the median of each available screened Yering daily series. Each daily run uses that date’s readings. Turbidity limits apply to blended plant inflow. The model uses a simplified route via Sugarloaf without a daily storage balance. Historical extraction restrictions, metered demand, measured source costs and seasonal Maroondah quality remain outside these tests.

## Source inventory and reuse

This inventory is the Task 24 handover for the Yering–Maroondah pilot. The candidate sheet identifies both sources and records available evidence. Empty operating fields mark unresolved inputs. Dataset B combines screened gauge values with illustrative costs, capacities and chemistry assumptions. Review findings and supporting sources will be recorded in this PR through Sprint 2. Any intake mappings, daily limits, demand or costs that remain unverified at handover will stay labelled as open items.

| Data used | Attribution and reuse terms |
|---|---|
| Maroondah and Sugarloaf storage | Melbourne Water Corporation. The [daily observed storage dataset](https://discover.data.vic.gov.au/dataset/water-supply-daily-volume-observed-for-storage-dams-operated-by-melbourne-water1) is listed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Pilot dates and reservoirs selected. |
| Maroondah inflow | Melbourne Water Corporation. The [major storage streamflow dataset](https://discover.data.vic.gov.au/dataset/water-supply-daily-streamflow-into-melbournes-4-major-harvesting-storage-dams1) is listed under CC BY 4.0. Pilot dates and reservoir selected. |
| Melbourne system bulk supply | Melbourne Water Corporation, offline system bulk supply extract. The exact publication and licence for this extract still need confirmation. |
| Yering pH and turbidity, Warrandyte flow and alkalinity | Obtained via WMIS. © State of Victoria (Department of Energy, Environment and Climate Action). [WMIS terms](https://data.water.vic.gov.au/copyright) apply CC BY 4.0 to departmental material and exclude third-party content. Station-level ownership and reuse terms require confirmation for third-party records, particularly Warrandyte alkalinity flagged as other-authority data. |
| Maroondah Aqueduct chemistry | Fan, Harris, Roddick and Booker (2001), *Water Research*, Table 1, p. 4457. Table 1 reports raw aqueduct water chemistry. The sampling date is unknown. |
| T2 summary and pilot scenarios | AquaBlend T2 handover credited for inherited model context. The pilot assumptions, derived summaries and comparison scenarios were prepared for Task 24. |

The workbook contains selected or aggregated data. The 9.54 MB Yering raw extract (`yering_229147_raw_ph_turbidity.csv`) is excluded from the PR. Check unresolved source terms before public redistribution.

## How to read the Yering sheets

`Yering Daily Quality` preserves the earlier daily summary after basic numeric screening. `Yering QC Daily` records raw counts, exclusions and screened daily medians. On 19 August 2004 the only turbidity reading was negative. There are 571 dates with a raw reading, 570 with a non-negative original median, and 548 with a screened median. Use the date to find the two screened inputs for each daily run.

### 21 November QC record

- **Scope.** 574 calendar dates from 7 February 2003 to 2 September 2004. Confirmed from supplied extracts.
- **pH.** 560/574 days; historical gauge median 7.14. Numeric screening only; WMIS QC not approved.
- **Turbidity old.** 19.05 NTU median of daily medians; 24 zero-median days. Provisional; retained in original CSV.
- **Turbidity screened.** 19.60 NTU; 548 days. Excluded 1,753 code-161 zero readings and 12 negatives; provisional.
- **Zero-reading cause.** WMIS quality code 161 flags readings affected by debris at the sensor. All 1,753 code-161 readings are zero in selected window.
- **Warrandyte alkalinity.** 64 observations; median 18.5 mg/L CaCO3; 1977–1997. Code 65 (other authority data; validation not supplied); not Yering or Maroondah intake.
- **Warrandyte flow.** 16,319 rate readings; 574 days. Daily median of intraday ML/day rates; NOT daily total nor licensed extraction.
- **Capacity & cost.** Unverified for both sources. Do not populate operational capacity or costs.
- **Model readiness.** False. No team-approved blending model input yet.

The Warrandyte median flow fell below 245 ML/day on 106 dates. This is a downstream flow comparison. Melbourne Water described the 245 ML/day environmental flow threshold at Yering Gorge in its [2003–04 Annual Report, pp. 25–26](https://www.melbournewater.com.au/sites/default/files/2003-04%20Annual%20Report.pdf#page=27).
