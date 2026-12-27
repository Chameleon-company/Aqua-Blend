# Yering–Maroondah pilot | Data checks and seasonal results

[Task 24, PR #77](https://github.com/Chameleon-company/Aqua-Blend/pull/77) supplies the workbook and blending experiment. These checks help reviewers trace a skipped or infeasible date back to its inputs and identify measurements worth investigating. The period runs from 7 February 2003 to 2 September 2004.

## Run from the repository root

```sh
cd Data_sci_scripts/yering-maroondah-pilot
python -m pip install "openpyxl>=3.1,<4" "matplotlib>=3.8,<4"
python -m unittest -v test_validate_pilot
python validate_pilot.py
```

For charts, open [validate_pilot_data.ipynb](validate_pilot_data.ipynb) in a Python 3 notebook environment with those packages installed. Restart the kernel and run all cells from this folder. The existing pilot requirements also include both libraries. The default checks use only the workbook in this folder. Python 3.12 was used for verification.

Local outputs under `my_results/` are replaced on rerun. Optional outputs from earlier runs can remain. Check the current run messages before using them.

| Output | How to use it |
| --- | --- |
| `inlet_audit.csv` | Filter by date or missing input. Compare the minimum achievable inlet turbidity with each limit. |
| `yering_daily_range_flags.csv` | Inspect the minimum, maximum, reading count and threshold for each flagged date. |
| `seasonal_summary.csv` | Compare each season using the count of assessed dates as the denominator for infeasibility. |
| `seasonal_patterns.png` and `november_turbidity.png` | Open the notebook to generate both charts and inspect the November event in context. |

## What the workbook can verify

The checks target this historical snapshot. If it changes, investigate differences before revising the expected values.

- Check candidate identifiers, station 229147, both readiness flags, aqueduct units and values, assumed network limits and demand.
- Reject duplicate date keys and check all 574 dates. Compare 2,296 values and their units across **Reservoir Daily** and **Daily Co-Dated**. Storage is in ML. Inflow and system supply are in ML/day. Neither gives the pilot's withdrawal limit.
- Check screened counts against the original turbidity counts, 12 negative readings and 1,753 code-161 exclusions. The median of 548 screened daily turbidity medians is 19.60 NTU. The median of 560 daily pH medians is 7.14.
- The 40 skipped dates comprise 14 missing pH values and 26 missing turbidity values. A separate illustration substitutes 19.60 NTU on 19 April 2004. This would allow a blend at 12 NTU. The audit keeps that date skipped.

### Which measurements need review?

For each parameter, subtract the daily minimum from the maximum using **Yering Daily Quality**. Require at least two screened readings and both extrema. Omit turbidity ranges on dates with negative or code-161 exclusions because original extrema may include those readings. Compare each positive range to the nearest-rank 99th percentile, including ties.

| Parameter | Eligible dates | Range threshold | Flagged dates |
| --- | ---: | ---: | ---: |
| Turbidity | 540 | 208 NTU | 6 |
| pH | 560 | 0.33 pH units | 6 |

This rule prioritises unusually wide ranges even in valid data. Sampling frequency can affect the range. Keep all values pending review of quality codes and station records.

On 15 November 2003, 86 readings ranged from 27.6 to 254.4 NTU. The daily range alone cannot establish when the change occurred. The separate raw extract shows a fall from 254.4 at 03:15 to 27.6 NTU at 03:30. The highest daily median, 237.3 NTU on 17 November, occurred during six consecutive days above 100 NTU. Neither observation establishes a sensor fault.

## Independent inlet check

Assume 100 ML/day demand, Yering capped at 70 ML/day and Maroondah at 60 ML/day. Yering must supply 40–70 ML/day. For Yering flow x and turbidity T, calculate `(x × T + (100 − x) × 2.8) / 100` at both endpoints. This linear expression reaches its minimum at an endpoint. A minimum equal to the limit passes. Both pH and turbidity must be present under the original input rule. pH does not enter this equation.

For example, on 25 May 2003 the Yering median was 25.9 NTU. Even at 40 ML/day from Yering the blend reaches 12.04 NTU, just above the 12 NTU limit.

| Inlet limit | Feasible | Infeasible | Skipped |
| --- | ---: | ---: | ---: |
| 10,000 NTU (loose comparison) | 534 | 0 | 40 |
| 100 NTU | 534 | 0 | 40 |
| 12 NTU | 355 | 179 | 40 |

This checks inlet feasibility with other constraints assumed non-binding. It does not optimise cost, validate treatment, or rerun the MILP. The 2.8 NTU Maroondah Aqueduct value is a fixed historical proxy. The sampling date, pilot-period outlet quality, transfer limits, demand and costs remain unverified for operational use.

## Seasonal results at 12 NTU

| Season | Dates | Median NTU | Median pH | Feasible | Infeasible | Skipped | Infeasible among assessed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Summer (Dec–Feb) | 113 | 20.80 | 7.35 | 69 | 44 | 0 | 38.9% |
| Autumn (Mar–May) | 184 | 16.00 | 7.07 | 129 | 26 | 29 | 16.8% |
| Winter (Jun–Aug) | 184 | 22.53 | 6.88 | 104 | 69 | 11 | 39.9% |
| Spring (Sep–Nov) | 93 | 21.75 | 7.65 | 53 | 40 | 0 | 43.0% |

Winter had the highest median turbidity. Spring had the highest infeasible share, with only 93 dates. Each median uses all available values for that parameter. Unequal coverage and the fixed proxy limit extrapolation to other years or to Maroondah.

## Optional checks

**Weather.** Set `run_weather = True` in section 5 or run `python weather_analysis.py`. The first run downloads NOAA GHCN-Daily station files [ASN00086383](https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/ASN00086383.dly) and [ASN00086070](https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/ASN00086070.dly). For offline use place both files under `my_results/weather/` with their original names. The script reuses cached files. Updated station records may change these exploratory results.

The parser excludes missing values and nonblank measurement or quality flags, and converts tenths to mm or °C. It matches calendar dates without resolving observation times. Inspect `matched_days.csv`, `rain_groups.csv` and `correlations.csv` in the weather folder. Correlations use paired observations and average ranks for ties.

In the cached data, 22 dates lacked a complete three-day rainfall history. Of 512 assessed dates with complete prior rain, 28 of 44 blends were infeasible after at least 20 mm at Coldstream, compared with 42 of 147 after zero rain. The spring rank correlation with turbidity changed from −0.267 to +0.022 when 11–20 November was omitted. This window was selected after inspection. Retain both wet and dry examples for testing. Local rain alone cannot establish the cause of a change.

**Source extracts.** If available, add `--raw path/to/yering.csv` and/or `--reservoir path/to/reservoir.csv` to the validation command. Use complete pilot extracts. The Yering CSV needs `station_id,datetime,parameter,unit,value,quality_code` with ISO timestamps, parameters pH and Turbidity, and units pH and NTU. The reservoir CSV needs `date,measure,source,value,unit` consistent with Reservoir Daily.

The raw check reproduces daily summaries and writes `yering_quality_flags.csv` for adjacent 15-minute readings changing by at least 100 NTU or 0.20 pH units. It excludes negative or code-161 turbidity and out-of-range pH from those comparisons. These provisional thresholds require team review. The original input files, cached station data and generated results stay local.
