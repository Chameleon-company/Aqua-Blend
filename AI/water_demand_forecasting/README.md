# AquaBlend – Water Demand Forecasting

## Overview

This folder contains the proposed mathematical formulation for water demand forecasting in the AquaBlend AI stream, together with a historical dataset and reproducible exploratory data analysis (EDA).

The objective is to develop a reusable forecasting framework that can provide future demand estimates as inputs to the AquaBlend mixed-integer linear programming (MILP) optimisation model. Melbourne Water's daily bulk supplied water volume is used as an initial case study and as a proxy for aggregate water demand, rather than a direct measurement of end-user consumption.

## Mathematical formulation

The [mathematical formulation (PDF)](mathematical_formulation_for_water_demand_forecasting.pdf) covers:

- Data description, modelling assumptions and the supply-based demand proxy.
- General forecasting formulation and historical and calendar feature construction.
- Persistence and weekly seasonal naive baseline models.
- Ridge Regression, feature standardisation and analytical parameter estimation.
- Chronological training, validation, model selection and forecast evaluation.
- Melbourne Water case study and exploratory data analysis.
- Hand-worked numerical examples of feature construction, forecasting and Ridge Regression.
- Limitations and proposed integration with the AquaBlend MILP model.

The LaTeX source mathematical_formulation_for_water_demand_forecasting.tex is included for future revisions.

## Folder structure

```text
water_demand_forecasting/
├── README.md
├── mathematical_formulation_for_water_demand_forecasting.pdf
├── mathematical_formulation_for_water_demand_forecasting.tex
├── exploratory_data_analysis.py
├── requirements.txt
├── data/
│   └── Melbourne_Water_Daily_Bulk_Supply_2010_2019.csv
└── figures/
    ├── forecasting_framework.png
    ├── historical_supply.png
    ├── monthly_seasonality.png
    ├── weekday_seasonality.png
    ├── training_acf.png
    └── forecasting_to_MILP_workflow.webp
```

## Historical dataset

The included CSV contains 3,652 daily observations from 1 January 2010 to 31 December 2019, with supplied water volume measured in megalitres (ML).

Source: Melbourne Water Corporation, [Water Supply - Daily Volume Drawn from storage dams operated by Melbourne Water](https://discover.data.vic.gov.au/dataset/water-supply-daily-volume-drawn-from-storage-dams-operated-by-melbourne-water1), available through the DataVic catalogue.

| Column | Description |
| --- | --- |
| `date_melbourne` | Local reporting date in Melbourne |
| `supplied_ML` | Daily bulk supplied water volume (ML) |
| `recorddate_utc` | Original UTC timestamp |
| `ObjectId` | Source record identifier |

Local reporting dates are used for chronological splitting and calendar-based analysis. The script validates their consistency with the UTC timestamps, accounting for Melbourne daylight saving time.

The proposed chronological data split is:

| Period | Role | Observations | Usable targets |
| --- | --- | ---: | ---: |
| 2010–2017 | Training | 2,922 | 2,894 |
| 2018 | Validation | 365 | 365 |
| 2019 | Evaluation | 365 | 365 |
| **Total** | | **3,652** | **3,624** |

The 2019 period has previously been examined in exploratory forecasting work and is designated for retrospective evaluation, not independent assessment.

## Running the exploratory data analysis

From the `water_demand_forecasting` folder, install the required Python packages:

```bash
python -m pip install -r requirements.txt
```

Run the analysis using the included dataset:

```bash
python exploratory_data_analysis.py
```

Alternatively, provide the path to a CSV with the same schema and complete 2010–2019 reporting calendar:

```bash
python exploratory_data_analysis.py path/to/dataset.csv
```

The script:

- Validates the historical data, including date uniqueness, calendar completeness, timezone consistency and positive, finite supplied volumes.
- Calculates the descriptive statistics and chronological data splitting reported in Tables 2 and 3 of the mathematical formulation.
- Calculates the number of usable targets for optional refitting on the combined training and validation periods.
- Generates the following four figures, corresponding to Figures 2–5 in the formulation.

| Output file | Description |
| --- | --- |
| `figures/historical_supply.png` | Daily supplied volume (2010–2019) and chronological data-splitting boundaries |
| `figures/monthly_seasonality.png` | Mean daily supplied volume by calendar month |
| `figures/weekday_seasonality.png` | Mean daily supplied volume by weekday |
| `figures/training_acf.png` | Sample autocorrelation for lags 1–28 days |

Descriptive statistics are calculated over the complete historical dataset. Seasonal and autocorrelation analyses use only the 2010–2017 training period.

The tables are printed to the terminal, and the generated figures are saved in the `figures/` directory, replacing existing files with the same names. The two conceptual diagrams, `forecasting_framework.png` (Figure 1) and `forecasting_to_MILP_workflow.webp` (Figure 6), are supplied separately and are not generated by the EDA script.

The hand-worked examples in Sections 7.4 and 7.5 use synthetic data and can be reproduced manually without running the script.

## Proposed forecasting-to-MILP integration

The forecasting framework is designed to support demand inputs to the existing AquaBlend MILP optimisation model.

Where suitable zone-level historical demand data are available, zone-level forecasts can be mapped to the required demand inputs. Where only aggregate supplied water volumes are available, illustrative zone-level demand scenarios may be constructed using explicit allocation assumptions. Such assumptions require validation before operational use.

The following diagram (Figure 6 in the mathematical formulation) illustrates the proposed workflow, including the distinction between aggregate demand scenarios and mapping forecasts to separate demand zones.

See Section 8.2 of the mathematical formulation for the proposed integration approach.

## Current status and future work

This contribution establishes the mathematical framework and provides the historical dataset, reproducible EDA and hand-worked examples.

The current Python script performs exploratory data analysis only. It does not implement forecasting model training, hyperparameter selection, empirical forecasting evaluation or MILP integration.

Future work includes:

- Implementing the proposed feature construction and forecasting models.
- Performing chronological model training, validation and retrospective evaluation.
- Assessing forecasting performance on a previously unexamined period.
- Validating the mapping from forecast outputs to MILP demand inputs and implementing the integration.
