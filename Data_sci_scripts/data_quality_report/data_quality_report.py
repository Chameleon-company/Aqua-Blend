"""
Data-quality report: missing data, date gaps and sampling frequency for Final_Data.

Applies the data-wrangling conventions (Data_sci_scripts/Documentation.md, Draft v0.4):
- all-zero rows (ph, temperature and turbidity all 0) keep their raw values
  and are flagged `all_zero_reading`; lone zeros are flagged `suspect_zero`
- missing dates (no row) and suspect dates (row with flagged readings)
  are counted separately
- stations with daily records and irregular stations are never mixed
  in the same gap check

Input is a CSV export of Final_Data. The script only reads the file:
nothing in the database is changed.

Usage (from the repository root):
    python Data_sci_scripts/data_quality_report/data_quality_report.py --input Final_Data.csv

Writes data_quality_report.md next to this script and the three CSV files to
output/ beside it. Use --out to write the same layout somewhere else.
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

ZERO_FIELDS = ["ph", "temperature", "turbidity"]
REPORTED_COLUMNS = [
    "ph", "turbidity", "temperature", "alkalinity", "colour",
    "capacity_ml", "cost_per_ml", "measurement_datetime",
]

# Section 5 plausible ranges (proposed data-validation bounds).
RANGES = {
    "ph": (4.0, 10.5),
    "alkalinity": (5.0, 200.0),
    "temperature": (0.1, 40.0),
}
TURBIDITY_EXTREME = 500.0

FLAG_COLUMNS = ["all_zero_reading", "suspect_zero", "extreme_value",
                "ph_out_of_range", "alkalinity_out_of_range", "temperature_out_of_range",
                "duplicate_timestamp"]

DAILY_SHARE = 0.9          # share of 1-day steps needed to treat a station as daily
LOW_COVERAGE_SHARE = 0.20  # Section 6 suggested threshold, still to be agreed
DATA_ENDED_DAYS = 30       # valid data stopping this long before the window end


# ---------------------------------------------------------------------------
# Loading and flags
# ---------------------------------------------------------------------------


def load(path: Path) -> tuple[pd.DataFrame, int]:
    df = pd.read_csv(path, dtype={"source_id": str, "source_name": str})
    df.columns = [c.strip().lower() for c in df.columns]
    for col in ["ph", "turbidity", "temperature", "alkalinity", "colour",
                "capacity_ml", "cost_per_ml"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = pd.NA
    df["source_id"] = df["source_id"].str.strip()
    df["raw_datetime"] = df["measurement_datetime"]
    df["measurement_datetime"], df["has_timezone"] = normalise_timestamps(df["raw_datetime"])
    unparsed = int(df["measurement_datetime"].isna().sum() - df["raw_datetime"].isna().sum())
    df["date"] = df["measurement_datetime"].dt.normalize()
    return df, unparsed


TZ_SUFFIX = r"(?:Z|[+-]\d{2}:?\d{2})$"


def normalise_timestamps(raw: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Convert every timestamp to one form before it is compared.

    Accepts ISO 8601 text with or without a timezone, for example
    `2024-01-01 00:00:00`, `2024-01-01T00:00:00Z` and
    `2024-01-01T11:00:00+11:00`. Values with a timezone are converted to UTC.
    Values without one are treated as UTC, because the source timezone is not
    yet confirmed (conventions, section 8, question 4). The result is returned
    without a timezone so dates group the same way for every row.
    """
    text = raw.astype("string").str.strip()
    has_tz = text.str.contains(TZ_SUFFIX, regex=True, na=False)
    parsed = pd.to_datetime(text, errors="coerce", utc=True, format="ISO8601")
    return parsed.dt.tz_localize(None), has_tz


def add_flags(df: pd.DataFrame) -> pd.DataFrame:
    zeros = pd.DataFrame({f: df[f].eq(0) for f in ZERO_FIELDS}).fillna(False)
    df["all_zero_reading"] = zeros.all(axis=1)
    df["suspect_zero"] = zeros.any(axis=1) & ~df["all_zero_reading"]
    df["extreme_value"] = df["turbidity"].gt(TURBIDITY_EXTREME).fillna(False)
    for col, (lo, hi) in RANGES.items():
        v = df[col]
        df[f"{col}_out_of_range"] = (v.lt(lo) | v.gt(hi)).fillna(False)
    df["suspect_row"] = df["all_zero_reading"] | df["suspect_zero"]
    # Duplicates are found on the normalised timestamp, not the raw text, so
    # the same moment written in two formats is still caught.
    key = df["measurement_datetime"].notna()
    df["duplicate_timestamp"] = False
    df.loc[key, "duplicate_timestamp"] = df.loc[key].duplicated(
        ["source_id", "measurement_datetime"], keep=False
    )
    return df


# ---------------------------------------------------------------------------
# Station analysis
# ---------------------------------------------------------------------------


def runs(dates: list[pd.Timestamp]) -> list[tuple[date, date, int]]:
    """Group sorted dates into runs of consecutive days."""
    out = []
    if not dates:
        return out
    start = prev = dates[0]
    for d in dates[1:]:
        if (d - prev).days == 1:
            prev = d
            continue
        out.append((start.date(), prev.date(), (prev - start).days + 1))
        start = prev = d
    out.append((start.date(), prev.date(), (prev - start).days + 1))
    return out


def classify(g: pd.DataFrame) -> str:
    dates = g["date"].dropna().drop_duplicates().sort_values()
    if len(dates) < 2:
        return "irregular"
    steps = dates.diff().dropna().dt.days
    return "daily" if (steps == 1).mean() >= DAILY_SHARE else "irregular"


def analyse(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.dropna(subset=["date"])
    freq = {sid: classify(g) for sid, g in df.groupby("source_id")}
    daily_ids = [s for s, f in freq.items() if f == "daily"]
    window_end = df[df["source_id"].isin(daily_ids)]["date"].max() if daily_ids else None

    stations, gap_rows = [], []
    for sid, g in df.groupby("source_id"):
        g = g.sort_values("date")
        name = g["source_name"].mode().iat[0] if g["source_name"].notna().any() else ""
        present = set(g["date"])
        suspect = set(g.loc[g["suspect_row"], "date"]) - set(g.loc[~g["suspect_row"], "date"])
        valid = present - suspect
        row = {
            "source_id": sid,
            "source_name": name,
            "frequency": freq[sid],
            "rows": len(g),
            "first_date": g["date"].min().date(),
            "last_date": g["date"].max().date(),
            "last_valid_date": max(valid).date() if valid else None,
            "all_zero_rows": int(g["all_zero_reading"].sum()),
            "suspect_zero_rows": int(g["suspect_zero"].sum()),
            "temperature_missing": int(g["temperature"].isna().sum()),
            "alkalinity_missing": int(g["alkalinity"].isna().sum()),
        }
        alk = g["alkalinity"].dropna()
        row["alkalinity_constant"] = bool(len(alk) > 1 and alk.nunique() == 1)

        if freq[sid] == "daily":
            expected = pd.date_range(g["date"].min(), window_end, freq="D")
            missing = sorted(set(expected) - present)
            row.update({
                "expected_dates": len(expected),
                "missing_dates": len(missing),
                "suspect_dates": len(suspect),
                "valid_dates": len(valid),
                "coverage_pct": round(100 * len(valid) / len(expected), 1),
            })
            row["low_coverage"] = (len(missing) + len(suspect)) / len(expected) > LOW_COVERAGE_SHARE
            row["data_ended"] = bool(
                valid and (window_end - max(valid)).days > DATA_ENDED_DAYS
            )
            for kind, ds in (("missing", missing), ("suspect", sorted(suspect))):
                for start, end, length in runs(ds):
                    gap_rows.append({"source_id": sid, "source_name": name, "kind": kind,
                                     "start": start, "end": end, "days": length})
        else:
            steps = g["date"].drop_duplicates().diff().dropna()
            row.update({
                "median_interval_days": int(steps.dt.days.median()) if len(steps) else None,
                "max_interval_days": int(steps.dt.days.max()) if len(steps) else None,
                "suspect_dates": len(suspect),
                "valid_dates": len(valid),
            })
            if len(steps):
                i = steps.dt.days.idxmax()
                end = g.loc[i, "date"]
                row["longest_gap"] = f"{(end - steps[i]).date()} to {end.date()}"
        stations.append(row)

    stations = pd.DataFrame(stations)
    int_cols = ["expected_dates", "missing_dates", "suspect_dates", "valid_dates",
                "median_interval_days", "max_interval_days"]
    for col in int_cols:
        if col in stations.columns:
            stations[col] = stations[col].astype("Int64")
    for col in ["low_coverage", "data_ended"]:
        if col in stations.columns:
            stations[col] = stations[col].astype("boolean")
    return stations, pd.DataFrame(gap_rows)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_None._\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(lines) + "\n"


def write_report(df, stations, gaps, unparsed, out: Path, source: str) -> None:
    n = len(df)
    daily = stations[stations["frequency"] == "daily"]
    irregular = stations[stations["frequency"] == "irregular"]
    dupes = int(df.loc[df["measurement_datetime"].notna()]
                .duplicated(["source_id", "measurement_datetime"]).sum())
    with_tz = int(df["has_timezone"].sum())
    midnight = int((df["measurement_datetime"].dt.strftime("%H:%M:%S") == "00:00:00").sum())

    missing = pd.DataFrame({
        "column": REPORTED_COLUMNS,
        "filled": [int(df[c].notna().sum()) for c in REPORTED_COLUMNS],
    })
    missing["missing"] = n - missing["filled"]
    missing["missing_pct"] = (100 * missing["missing"] / n).round(1)

    flags = pd.DataFrame({
        "flag": FLAG_COLUMNS,
        "rows": [int(df[c].sum()) for c in FLAG_COLUMNS],
    })

    daily_cols = ["source_id", "source_name", "first_date", "last_valid_date", "expected_dates",
                  "missing_dates", "suspect_dates", "coverage_pct", "low_coverage", "data_ended"]
    flagged_daily = daily[daily["low_coverage"] | daily["data_ended"] |
                          (daily["missing_dates"] > 0) | (daily["suspect_dates"] > 0)]
    irr_cols = ["source_id", "source_name", "rows", "first_date", "last_date",
                "median_interval_days", "max_interval_days", "longest_gap", "suspect_dates"]
    longest = gaps.sort_values("days", ascending=False).head(15) if not gaps.empty else gaps

    window = (f"{daily['first_date'].min()} to {daily['last_date'].max()}"
              if not daily.empty else "n/a")

    text = f"""# Data-quality report: missing data, date gaps and sampling frequency

**Source:** `{source}` (CSV export of `Final_Data`, read only)
**Conventions applied:** data-wrangling conventions, Draft v0.4
**Rows:** {n:,} · **Monitoring locations:** {len(stations)} · **Stations with daily records:** {len(daily)} · **Irregular stations:** {len(irregular)}

## 1. Summary

- {len(daily)} stations have daily records over {window}. {int((daily['missing_dates'] == 0).sum())} of them have no missing dates.
- {int(df['all_zero_reading'].sum()):,} rows have pH, temperature and turbidity all 0 (`all_zero_reading`). They keep their raw values and are counted as suspect dates, not as coverage.
- {int(daily['data_ended'].sum())} daily station(s) stop having valid readings more than {DATA_ENDED_DAYS} days before the end of the window (`data_ended`).
- {int(daily['low_coverage'].sum())} daily station(s) are missing or suspect on more than {LOW_COVERAGE_SHARE:.0%} of expected dates (`low_coverage`, threshold still to be agreed).
- Duplicate `source_id` + `measurement_datetime` rows: {dupes}, compared after normalising timestamps to UTC, so the same moment written in different formats is caught. Unparseable timestamps: {unparsed}. Timestamps with an explicit timezone: {with_tz:,}; timestamps without one are treated as UTC until the source timezone is confirmed.

## 2. Missing values by column

A recorded 0 counts as filled here; zeros are reported separately in section 3.

{md_table(missing)}
## 3. Quality flags (conventions, sections 5 and 7)

{md_table(flags)}
Rows by station with `all_zero_reading`:

{md_table(stations.loc[stations['all_zero_rows'] > 0, ['source_id', 'source_name', 'all_zero_rows']])}
## 4. Sampling frequency

Frequency is inferred from the data: a station is **daily** if at least {DAILY_SHARE:.0%} of the steps between its recorded dates are one day; otherwise it is **irregular**. Daily coverage in the export does not prove the original measurements were taken daily (conventions, section 8, question 3).

- {midnight:,} of {n:,} rows are timestamped `00:00:00`.

### 4.1 Irregular stations

These are not included in the daily gap check.

{md_table(irregular.reindex(columns=irr_cols))}
## 5. Date gaps at stations with daily records

**Missing dates** have no row. **Suspect dates** have a row, but every reading on that date is flagged (`all_zero_reading` or `suspect_zero`). Only these two zero flags make a date suspect: a date flagged only for high turbidity (`extreme_value`) or an out-of-range value still counts towards coverage, because a high reading may be a real event such as a flood. Expected dates run from each station's first date to the end of the daily window ({daily['last_date'].max() if not daily.empty else 'n/a'}).

### 5.1 Stations with missing or suspect dates

{md_table(flagged_daily.reindex(columns=daily_cols))}
Stations with daily records and no missing or suspect dates: {len(daily) - len(flagged_daily)}.

### 5.2 Longest runs

{md_table(longest)}
The full list is in `gap_runs.csv`.

## 6. Placeholder values

Stations where every non-empty `alkalinity` value is the same (`constant_value`): {int(stations['alkalinity_constant'].sum())}.

{md_table(stations.loc[stations['alkalinity_constant'], ['source_id', 'source_name']])}
## 7. Output files

- `output/station_summary.csv`: one row per monitoring location
- `output/gap_runs.csv`: every run of missing or suspect dates
- `output/flagged_rows.csv`: `record_id` and flags for every flagged row
"""
    (out / "data_quality_report.md").write_text(text, encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", required=True, type=Path, help="CSV export of Final_Data")
    p.add_argument("--out", default=Path(__file__).resolve().parent, type=Path,
                   help="folder for data_quality_report.md; the CSVs go in its output/ subfolder "
                        "(default: this script's folder)")
    args = p.parse_args()
    csv_dir = args.out / "output"
    csv_dir.mkdir(parents=True, exist_ok=True)

    df, unparsed = load(args.input)
    df = add_flags(df)
    stations, gaps = analyse(df)

    stations.to_csv(csv_dir / "station_summary.csv", index=False)
    gaps.to_csv(csv_dir / "gap_runs.csv", index=False)
    flag_cols = FLAG_COLUMNS
    keep = [c for c in ["record_id", "source_id", "raw_datetime"] if c in df.columns]
    df.loc[df[flag_cols].any(axis=1), keep + flag_cols].rename(
        columns={"raw_datetime": "measurement_datetime"}
    ).to_csv(csv_dir / "flagged_rows.csv", index=False)
    write_report(df, stations, gaps, unparsed, args.out, args.input.name)
    print(f"Report written to {args.out / 'data_quality_report.md'}")
    print(f"CSV files written to {csv_dir}")


if __name__ == "__main__":
    main()
