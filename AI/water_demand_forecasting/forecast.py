"""Assess one-day and direct longer-horizon OLS forecasts.
Create demand forecasts for MILP integration.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data/Melbourne_Water_Daily_Bulk_Supply_2010_2019.csv"
LAGS = (1, 2, 3, 7, 14, 28)
WINDOWS = (7, 14, 28)
CANDIDATES = ("Persistence", "Weekly seasonal naive", "OLS K=0", "OLS K=1", "OLS K=2")
HORIZONS = (*range(1, 15), 21, 28)
FOURIER_ORDERS = (0, 1, 2)
MILP_COLUMNS = (
    "experiment", "target_date", "forecast_origin", "horizon_days", "fitting_cutoff",
    "selected_model", "selected_forecast_ML", "reporting_interval_days", "demand_ML_per_day",
)


def load_series(path: Path) -> pd.Series:
    frame = pd.read_csv(path)
    dates = pd.to_datetime(frame["date_melbourne"], format="%Y-%m-%d", errors="raise")
    if dates.duplicated().any():
        raise ValueError("Duplicate reporting dates in the supplied CSV.")
    local_dates = (
        pd.to_datetime(frame["recorddate_utc"], utc=True, errors="raise")
        .dt.tz_convert("Australia/Melbourne").dt.tz_localize(None).dt.normalize()
    )
    if not local_dates.eq(dates).all():
        raise ValueError("Local reporting dates disagree with the UTC timestamps.")
    y = pd.Series(
        pd.to_numeric(frame["supplied_ML"], errors="raise").to_numpy(dtype=float),
        index=pd.DatetimeIndex(dates), name="observed_ML",
    ).sort_index()
    if not y.index.equals(pd.date_range("2010-01-01", "2019-12-31", freq="D")):
        raise ValueError("Expected every daily date in 2010-2019; no filling or dropping dates.")
    if not np.isfinite(y.to_numpy()).all() or (y <= 0).any():
        raise ValueError("This case study requires finite, strictly positive volumes.")
    return y


def make_features(y: pd.Series, order: int, horizon: int = 1) -> pd.DataFrame:
    """At target d, history ends at origin o=d-h.
    Lag k is Y[o+1-k]. Rolling windows include Y[o] and earlier observations.
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise ValueError("The forecast horizon must be a positive integer number of days.")
    if order not in FOURIER_ORDERS:
        raise ValueError("The annual Fourier order must be 0, 1 or 2.")
    x = pd.DataFrame(index=y.index)
    for lag in LAGS:
        x[f"lag_{lag}"] = y.shift(horizon + lag - 1)
    previous = y.shift(horizon)
    for window in WINDOWS:
        x[f"mean_{window}"] = previous.rolling(window).mean()
        x[f"std_{window}"] = previous.rolling(window).std(ddof=1)
    dates = cast(pd.DatetimeIndex, y.index)
    for day in range(7):
        x[f"weekday_{day}"] = (dates.day_of_week== day).astype(float)
    phase = 2 * np.pi * (dates.day_of_year.to_numpy() - 1) / 365.2425
    for harmonic in range(1, order + 1):
        x[f"annual_sin_{harmonic}"] = np.sin(harmonic * phase)
        x[f"annual_cos_{harmonic}"] = np.cos(harmonic * phase)
    return x


def fit_ols(x: pd.DataFrame, y: pd.Series) -> dict:
    """Fit unpenalised, centred minimum-norm OLS in standardised coordinates.
    """
    a, target = x.to_numpy(dtype=float), y.to_numpy(dtype=float)
    if not x.index.equals(y.index) or not len(a):
        raise ValueError("Fitting predictors and targets must be nonempty and date-aligned.")
    if not np.isfinite(a).all() or not np.isfinite(target).all():
        raise ValueError("Fitting predictors and targets must be finite.")
    
    mean, sd = a.mean(axis=0), a.std(axis=0, ddof=0)
    scale = np.where(sd > 0, sd, 1.0)
    u = (a - mean) / scale
    u_mean = u.mean(axis=0)
    slopes, _, rank, _ = np.linalg.lstsq(u - u_mean, target - target.mean(), rcond=1e-12)

    return dict(
        columns=x.columns.tolist(), mean=mean, scale=scale, slopes=slopes,
        intercept=float(target.mean() - u_mean @ slopes), rank=int(rank),
    )


def predict_ols(x: pd.DataFrame, model: dict) -> np.ndarray:
    if x.columns.tolist() != model["columns"]:
        raise ValueError("Prediction features differ from the fitted feature order.")
    u = (x.to_numpy(dtype=float) - model["mean"]) / model["scale"]
    return np.maximum(0.0, model["intercept"] + u @ model["slopes"])


def metrics(observed, forecast) -> dict:
    y, p = np.asarray(observed, dtype=float), np.asarray(forecast, dtype=float)
    if y.shape != p.shape or not y.size or not np.isfinite(y).all() or not np.isfinite(p).all():
        raise ValueError("Scoring requires aligned, finite, nonempty observations and forecasts.")
    if (y <= 0).any():
        raise ValueError("MAPE in this case study requires strictly positive observations.")
    error = y - p  # Positive bias means underprediction.
    return dict(
        n_dates=len(y), MAE_ML=float(np.abs(error).mean()),
        RMSE_ML=float(np.sqrt(np.mean(error**2))), Bias_ML=float(error.mean()),
        MAPE_percent=float(100 * np.mean(np.abs(error) / y)),
        underprediction_days=int((error > 1e-8).sum()),
    )


def assess_one_day(y: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    features = {order: make_features(y, order).dropna() for order in FOURIER_ORDERS}
    # load_series creates a DatetimeIndex, which feature construction preserves.
    dates = cast(pd.DatetimeIndex, features[0].index)
    training = dates <= pd.Timestamp("2017-12-31")
    validation = (dates >= pd.Timestamp("2018-01-01")) & (dates <= pd.Timestamp("2018-12-31"))
    evaluation = (dates >= pd.Timestamp("2019-01-01")) & (dates <= pd.Timestamp("2019-12-31"))
    if (int(training.sum()), int(validation.sum()), int(evaluation.sum())) != (2894, 365, 365):
        raise ValueError("Unexpected usable target counts for the declared chronological split.")
    selected: str | None = None
    all_metrics: list[pd.DataFrame] = []
    all_predictions: list[pd.DataFrame] = []
    for period, assessment, fitting in (
        ("validation_2018", validation, training),
        ("evaluation_2019", evaluation, training | validation),
    ):
        target_dates = cast(pd.DatetimeIndex, dates[assessment])
        fitting_dates = cast(pd.DatetimeIndex, dates[fitting])
        frame = pd.DataFrame({
            "period": period, "target_date": target_dates,
            "forecast_origin": target_dates - pd.Timedelta(days=1),
            "fitting_cutoff": fitting_dates.max(), "horizon_days": 1,
            "observed_ML": y.loc[target_dates].to_numpy(),
        })
        rows = []
        for name in CANDIDATES:
            order = int(name[-1]) if name.startswith("OLS") else 0
            x = features[order]
            if name.startswith("OLS"):
                model = fit_ols(x.loc[fitting_dates], y.loc[fitting_dates])
                forecast = predict_ols(x.loc[target_dates], model)
            else:
                lag = "lag_1" if name == "Persistence" else "lag_7"
                forecast = x.loc[target_dates, lag].to_numpy()
            frame[name] = forecast
            rows.append(dict(
                period=period, model=name,
                n_predictors=x.shape[1] if name.startswith("OLS") else 1,
                **metrics(frame["observed_ML"], forecast),
            ))
        table = pd.DataFrame(rows)
        if period == "validation_2018":
            # Candidate order supplies the predefined exact-tie rule.
            best_position = int(np.argmin(table["MAE_ML"].to_numpy(dtype=float)))
            selected = str(table["model"].iloc[best_position])
        if selected is None:
            raise RuntimeError("Model selection on validation data must precede evaluation.")
        table["selected"] = table["model"].eq(selected)
        frame["selected_model"] = selected
        frame["selected_forecast_ML"] = frame[selected]
        frame["selected_error_ML"] = frame["observed_ML"] - frame[selected]
        all_metrics.append(table)
        all_predictions.append(frame)
    scores = pd.concat(all_metrics, ignore_index=True)
    predictions = pd.concat(all_predictions, ignore_index=True)
    return scores, predictions


def assess_extension(y: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Select K per horizon on 338 common 2018 dates, then assess 2019.
    """
    score_frames = []
    prediction_frames = []
    for horizon in HORIZONS:
        features = {
            order: make_features(y, order, horizon).dropna()
            for order in FOURIER_ORDERS
        }
        selected_order = None
        for year in (2018, 2019):
            period = f"{'validation' if year == 2018 else 'evaluation'}_{year}"
            cutoff = pd.Timestamp(year - 1, 12, 31)
            targets = pd.date_range(f"{year}-01-28", f"{year}-12-31", freq="D")
            origins = targets - pd.Timedelta(days=horizon)
            if len(targets) != 338 or (origins < cutoff).any():
                raise ValueError("Common targets must have origins on or after the fitting cutoff.")
            frame = pd.DataFrame({
                "period": period, "target_date": targets, "forecast_origin": origins,
                "fitting_cutoff": cutoff, "horizon_days": horizon,
                "observed_ML": y.loc[targets].to_numpy(),
            })
            rows = []
            for order in FOURIER_ORDERS:
                x = features[order]
                fitting = x.loc[:cutoff]
                if len(fitting) != (2894 if year == 2018 else 3259) - (horizon - 1):
                    raise ValueError("Unexpected usable fitting targets for the direct horizon.")
                model = fit_ols(fitting, y.loc[fitting.index])
                forecast = predict_ols(x.loc[targets], model)
                name = f"OLS K={order}"
                frame[name] = forecast
                rows.append(dict(
                    period=period, horizon_days=horizon, fourier_order=order, model=name,
                    n_predictors=x.shape[1], **metrics(frame["observed_ML"], forecast),
                ))
            table = pd.DataFrame(rows)
            if year == 2018:
                # Predefined order K=0,1,2 breaks exact validation-MAE ties.
                best_position = int(np.argmin(table["MAE_ML"].to_numpy(dtype=float)))
                selected_order = int(table["fourier_order"].iloc[best_position])
            if selected_order is None:
                raise RuntimeError("Select the Fourier order before evaluating the horizon.")
            selected_model = f"OLS K={selected_order}"
            table["selected"] = table["fourier_order"].eq(selected_order)
            frame["selected_model"] = selected_model
            frame["selected_forecast_ML"] = frame[selected_model]
            score_frames.append(table)
            prediction_frames.append(frame)
    return (
        pd.concat(score_frames, ignore_index=True),
        pd.concat(prediction_frames, ignore_index=True),
    )


def export_milp_forecasts(
    one_day_predictions: pd.DataFrame,
    extension_predictions: pd.DataFrame,
    output_dir: Path,
) -> Path:
    """Export evaluation forecasts and their timing/units"""
    frames = []
    for experiment, predictions in (
        ("one_day", one_day_predictions), ("extension", extension_predictions),
    ):
        frame = predictions.loc[predictions["period"].eq("evaluation_2019")].copy()
        frame["experiment"] = experiment
        # Horizon is lead time; each prediction remains one nominal daily volume.
        frame["reporting_interval_days"] = 1.0
        frame["demand_ML_per_day"] = frame["selected_forecast_ML"]
        frames.append(frame.loc[:, list(MILP_COLUMNS)])
    exports = pd.concat(frames, ignore_index=True)
    if exports.duplicated(["experiment", "target_date", "horizon_days"]).any():
        raise ValueError("MILP forecasts must be unique within each experiment/date/horizon.")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "demand_forecasts_for_milp.csv"
    exports.to_csv(path, index=False, date_format="%Y-%m-%d")
    return path


def run_forecasting(
    data: Path = DEFAULT_DATA,
    output_dir: Path = ROOT / "results",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    y = load_series(data)
    scores, predictions = assess_one_day(y)
    extension_scores, extension_predictions = assess_extension(y)
    export_milp_forecasts(predictions, extension_predictions, output_dir)
    return scores, predictions, extension_scores, extension_predictions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results",
                        help="Directory for the sole saved result: milp_forecasts.csv")
    args = parser.parse_args()

    scores, _, extension_scores, _ = run_forecasting(args.data, args.output_dir)
    print("One-day assessment: 365 target dates in each of 2018 and 2019")
    print(scores.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    winner = scores.loc[(scores["period"] == "evaluation_2019") & scores["selected"]].iloc[0]
    print(f"\nSelected on 2018 MAE: {winner['model']}")
    print(f"2019 retrospective MAE: {winner['MAE_ML']:.4f} ML; MAPE: {winner['MAPE_percent']:.4f}%")

    print("\nLonger Forecast Horizons Extension: 338 common target dates, January 28-December 31, in each year")
    validation = extension_scores.loc[extension_scores["period"].eq("validation_2018")]
    print("\n2018 validation scores (K selected separately per horizon):")
    print(validation.drop(columns="period").to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    evaluation = extension_scores.loc[
        extension_scores["period"].eq("evaluation_2019") & extension_scores["selected"]
    ]
    print("\n2019 evaluation of validation-selected extension OLS models:")
    print(evaluation.drop(columns=["period", "selected"]).to_string(
        index=False, float_format=lambda x: f"{x:.4f}",
    ))


if __name__ == "__main__":
    main()
