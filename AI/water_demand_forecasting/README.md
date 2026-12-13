# AquaBlend - Water Demand Forecasting

## Overview

This folder contains the mathematical formulation, historical dataset, exploratory data analysis (EDA), forecasting implementation and a preliminary forecasting-to-MILP integration example developed for the AquaBlend AI stream.

The objective is to develop a reusable forecasting framework that provides future demand estimates as inputs to the existing AquaBlend mixed-integer linear programming (MILP) model for minimum-cost water supply and treatment planning. Melbourne Water's daily bulk supplied water volume is used as a case study and a proxy for aggregate water demand, rather than a direct measurement of end-user consumption.

## Mathematical formulation

The [mathematical formulation (PDF)](mathematical_formulation_for_water_demand_forecasting.pdf) covers:

- Modelling assumptions, mathematical notation and the general forecasting framework.
- Historical and calendar feature construction.
- Persistence and weekly seasonal naive baseline models.
- Ordinary least squares (OLS), feature standardisation, analytical derivations and the SVD-based minimum-norm solution for rank-deficient designs.
- Data description and the supply-based demand proxy.
- Chronological training, model selection and forecast evaluation.
- Melbourne Water case study, EDA and hand-worked numerical examples.
- Limitations, proposed MILP integration and a preliminary integration example (Section 8.2).
- Preliminary one-day-ahead and longer-horizon forecasting results (Appendix A) and detailed historical feature derivations (Appendix B).

The LaTeX source (mathematical_formulation_for_water_demand_forecasting.tex) is included for future revisions.

## Folder structure

```text
water_demand_forecasting/
├── README.md
├── mathematical_formulation_for_water_demand_forecasting.pdf
├── mathematical_formulation_for_water_demand_forecasting.tex
├── exploratory_data_analysis.py
├── forecast.py
├── milp_integration_example.py
├── requirements.txt
├── data/
│   ├── Melbourne_Water_Daily_Bulk_Supply_2010_2019.csv
│   └── milp_integration_example_scenario.json
├── figures/
│   ├── forecasting_framework.png
│   ├── historical_supply.png
│   ├── bulk_supply_histogram.png
│   ├── monthly_seasonality.png
│   ├── weekday_seasonality.png
│   ├── training_acf.png
│   └── forecasting_to_MILP_workflow.png
└── results/
    └── demand_forecasts_for_milp.csv
```

## Historical dataset

The included CSV contains 3,652 daily observations from 1 January 2010 to 31 December 2019. Volumes are measured in megalitres (ML).

Source: Melbourne Water Corporation, [Water Supply - Daily Volume Drawn from storage dams operated by Melbourne Water](https://discover.data.vic.gov.au/dataset/water-supply-daily-volume-drawn-from-storage-dams-operated-by-melbourne-water1), available through the DataVic catalogue.

| Column | Description |
| --- | --- |
| `date_melbourne` | Local reporting date in Melbourne |
| `supplied_ML` | Daily bulk supplied water volume (ML) |
| `recorddate_utc` | Original UTC timestamp |
| `ObjectId` | Source record identifier |

Both the EDA and forecasting scripts validate the completeness and uniqueness of the daily reporting dates, their consistency with UTC timestamps, and the positivity and finiteness of observed volumes. The forecasting methodology assumes that historical observations are available by the forecast origin; publication delays are not modelled.

The chronological split for the main one-day-ahead configuration is:

| Period | Role | Observations | Usable targets |
| --- | --- | ---: | ---: |
| 2010–2017 | Training | 2,922 | 2,894 |
| 2018 | Validation | 365 | 365 |
| 2019 | Retrospective evaluation | 365 | 365 |
| **Total** | | **3,652** | **3,624** |

The first 28 observations provide the initial history for feature construction. Refitting on the combined training and validation periods gives 3,259 usable one-day-ahead fitting targets. The 2019 period has previously been examined and is not an independent, previously unseen test period.

## Setup

From the AquaBlend repository root:

```bash
cd AI/water_demand_forecasting
python -m pip install -r requirements.txt
```

The local requirements file covers NumPy, pandas and Matplotlib. Melbourne timezone data must also be available to Python (if missing, install `tzdata`).

The integration example additionally requires the existing `MILP/` module in the AquaBlend repository and its dependencies, including Pyomo and the solver required by that module. Follow the MILP module's setup instructions before running the integration example.

All commands below are run from the `water_demand_forecasting` folder.

## 1. Exploratory data analysis

```bash
python exploratory_data_analysis.py
```

The script prints descriptive statistics, chronological split counts and the combined training-validation fitting count. It generates five figures:

| Output file in `figures/` | Description |
| --- | --- |
| `historical_supply.png` | Daily supplied volume and chronological split boundaries |
| `bulk_supply_histogram.png` | Distribution of daily supplied volumes |
| `monthly_seasonality.png` | Mean daily supplied volume by month |
| `weekday_seasonality.png` | Mean daily supplied volume by weekday |
| `training_acf.png` | Sample autocorrelation at lags 1–28 days |

Descriptive statistics, the historical series and the histogram cover 2010–2019. Monthly and weekday summaries and autocorrelation use only the 2010–2017 training period.

The figures are saved to `figures/`, replacing existing files of the same name. The conceptual diagrams `forecasting_framework.png` and `forecasting_to_MILP_workflow.png` are supplied separately and are not generated by the EDA script.

An alternative CSV with the same schema and complete 2010–2019 reporting calendar can be specified:

```bash
python exploratory_data_analysis.py path/to/dataset.csv
```

## 2. Forecasting and accuracy assessment

```bash
python forecast.py
```

The script performs both the main one-day-ahead comparison and the direct longer-horizon extension.

### Model configuration

| Component | Configuration |
| --- | --- |
| Historical lags | 1, 2, 3, 7, 14 and 28 reporting days |
| Rolling statistics | Mean and sample standard deviation over 7, 14 and 28 days |
| Weekly seasonality | Seven target-date weekday indicators |
| Annual seasonality | Fourier orders K = 0, 1, 2 |
| OLS predictor counts | 19, 21 and 23, respectively (excluding intercept) |
| Estimation | Fitting-only standardisation and centred least squares (`numpy.linalg.lstsq`, `rcond=1e-12`) |
| Output transformation | Non-negative clipping after estimation |

Historical predictors use observations available through the forecast origin. Calendar features are constructed for the target date.

### One-day-ahead comparison

The candidates are persistence, weekly seasonal naive and OLS with K = 0, 1 or 2. They are compared on the 365 validation dates in 2018 using MAE. The selected model is retained for the 2019 retrospective evaluation; OLS configurations are refitted using the combined training and validation data for the reported comparisons.

The selected configuration is OLS with K = 1, with 21 predictors.

| Metric | Persistence | Selected OLS (K = 1) |
| --- | ---: | ---: |
| 2018 validation MAE (ML) | 80.8740 | 66.1144 |
| 2019 evaluation MAE (ML) | 78.6658 | 67.0545 |
| 2019 evaluation RMSE (ML) | 117.2603 | 104.5668 |
| 2019 evaluation MAPE (%) | 5.9317 | 4.9347 |

The selected OLS model reduces retrospective MAE by approximately 14.76% relative to persistence.

### Longer forecast horizons

The extension fits separate direct OLS models for horizons of 1–14, 21 and 28 days. The Fourier order is selected independently for each horizon using validation MAE. For comparability across horizons, validation and evaluation use the same calendar window (28 January to 31 December, 338 target dates in each year).

Each forecast estimates the volume for one target reporting day. A longer forecast horizon denotes a longer lead time, not a cumulative volume over multiple days.

### Forecasting outputs

The script prints the validation and retrospective evaluation metrics (MAE, RMSE, bias, MAPE and underprediction days) to the terminal. Its saved result is:

[`results/demand_forecasts_for_milp.csv`](results/demand_forecasts_for_milp.csv)

The CSV contains the validation-selected models' forecasts for the 2019 evaluation periods: 365 main one-day-ahead forecasts and 5,408 extension forecasts (338 dates × 16 horizons), for 5,773 rows in total.

| Column | Description |
| --- | --- |
| `experiment` | `one_day` or `extension` |
| `target_date` | Target reporting date |
| `forecast_origin` | Reporting date at the forecast origin |
| `horizon_days` | Forecast lead time in reporting days |
| `fitting_cutoff` | Last permitted fitting target date |
| `selected_model` | Model selected using validation MAE |
| `selected_forecast_ML` | Predicted daily supplied volume (ML) |
| `reporting_interval_days` | Nominal reporting interval duration (1 day) |
| `demand_ML_per_day` | Illustrative MILP demand input (ML/day) |

For the demonstration, daily supplied-volume forecasts are mapped numerically to daily demand rates using a nominal one-day reporting interval. This does not establish that supplied volume equals actual demand. The combination of `experiment`, `target_date` and `horizon_days` uniquely identifies a forecast.

Optional arguments:

```bash
python forecast.py --data path/to/dataset.csv --output-dir results
```

Running with the defaults regenerates the included forecast CSV.

## 3. Preliminary MILP integration example

The integration script demonstrates how a forecast can be passed into the existing AquaBlend MILP pipeline. It uses the included synthetic scenario with three water sources, one treatment plant and one aggregate demand zone, rather than a calibrated Melbourne Water network.

After generating the forecasts (or using the included forecast CSV), run:

```bash
python milp_integration_example.py
```

By default, the script reads the main one-day-ahead forecast for 1 January 2019 and replaces the original aggregate demand of 1,200 ML/day with 1,309.1336 ML/day. The remaining model inputs are unchanged.

It creates a temporary scenario, runs the existing data loader, preprocessing, optimisation and postprocessing functions, and prints the native solved-scenario JSON to the terminal. It performs one optimisation solve and does not modify the original scenario file.

To demonstrate another target date or horizon:

```bash
python milp_integration_example.py --date 2019-07-01 --horizon 7
```

The default experiment is `one_day` for horizon 1 and `extension` otherwise. Use `--experiment extension` to select the one-day forecast from the common-date extension instead. The requested experiment, date and horizon must exist in the forecast CSV.

Optional arguments `--repo`, `--predictions` and `--scenario` specify the AquaBlend repository root, forecast CSV and scenario JSON, respectively. Alternative scenarios must use inline source data and exactly one demand zone.

## Current status and future work

This contribution provides a mathematical framework, reproducible EDA, implemented OLS forecasting and retrospective accuracy assessment, together with a preliminary single-scenario integration demonstration.

The integration example verifies the forecasting-to-MILP interface for the supplied scenario. It does not validate a real operating network, multiple demand zones, all treatment configurations.

Further development includes:

- Validating observation availability and the relationship between supplied volume and actual demand.
- Assessing operational and economic outcomes under realised demand, and extending the framework to uncertainty-aware planning.

See Section 8.2 of the mathematical formulation for the proposed zone-level and aggregate forecasting integration approaches.
