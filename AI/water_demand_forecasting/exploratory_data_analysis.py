from pathlib import Path
from typing import cast
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.ticker as mticker

# Load historical Melbourne Water data
ROOT = Path(__file__).resolve().parent

path = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else ROOT / "data/Melbourne_Water_Daily_Bulk_Supply_2010_2019.csv"
)

d = pd.read_csv(path, parse_dates=["date_melbourne"])

# Data validation
assert d.date_melbourne.is_unique

assert (
    pd.to_datetime(d.recorddate_utc, utc=True)
    .dt.tz_convert("Australia/Melbourne")
    .dt.tz_localize(None)
    .dt.normalize()
    == d.date_melbourne
).all()

y = d.set_index("date_melbourne").supplied_ML.sort_index()

assert y.index.equals(
    pd.date_range("2010-01-01", "2019-12-31", freq="D")
)

assert (
    y.notna().all()
    and np.isfinite(y).all()
    and (y > 0).all()
)

# Training period for exploratory data analysis
t = y.loc["2010":"2017"]
training_dates = cast(pd.DatetimeIndex, t.index)

# Descriptive statistics of daily bulk supplied water volume
values = y.to_numpy(dtype=float)

table2 = pd.DataFrame({
    "Statistic": [
        "Number of observations",
        "Minimum (ML)",
        "Mean (ML)",
        "Median (ML)",
        "Sample standard deviation (ML)",
        "Maximum (ML)"
    ],
    "Value": [
        f"{y.count():,}",
        f"{np.min(values):,.0f}",
        f"{np.mean(values):,.2f}",
        f"{np.median(values):,.2f}",
        f"{np.std(values, ddof=1):,.2f}",
        f"{np.max(values):,.0f}"
    ]
})

print("\nDescriptive statistics of daily bulk supplied water volume, 2010-2019")
print(table2.to_string(index=False))

# Chronological data splitting and usable forecasting targets
lags = [1, 2, 3, 7, 14, 28]
rolling_windows = [7, 14, 28]
max_history = max(max(lags), max(rolling_windows))

usable = y.iloc[max_history:]

periods = [
    ("2010-2017", "Training", "2010-01-01", "2017-12-31"),
    ("2018", "Validation", "2018-01-01", "2018-12-31"),
    ("2019", "Evaluation", "2019-01-01", "2019-12-31")
]

table3 = pd.DataFrame([
    {
        "Period": period,
        "Role": role,
        "Observations": y.loc[start:end].count(),
        "Usable targets": usable.loc[start:end].count()
    }
    for period, role, start, end in periods
])

table3.loc[len(table3)] = {
    "Period": "Total",
    "Role": "",
    "Observations": table3["Observations"].sum(),
    "Usable targets": table3["Usable targets"].sum()
}

print("\nChronological data splitting and usable forecasting targets")
print(table3.to_string(index=False))

# Number of usable targets for optional refitting after model selection.
refit_count = usable.loc["2010":"2018"].count()
print(f"\nUsable targets for training + validation refitting: {refit_count:,}")


# Output figures directory
out = ROOT / "figures"
out.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 120,
    "savefig.dpi": 240
})


def finish(fig, ax, file):
    ax.grid(axis="y", alpha=0.22)
    fig.tight_layout()

    fig.savefig(
        out / file,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close(fig)


# Figure: Historical Daily Water Supply

fig, ax = plt.subplots(figsize=(9, 3.4))

ax.plot(
    y.index,
    y,
    lw=0.65,
    color="#356859",
    label="Daily supply"
)

ax.axvline(
    float(mdates.date2num(pd.Timestamp("2018-01-01"))),
    ls="--",
    lw=1,
    label="Period boundary"
)

ax.axvline(
    float(mdates.date2num(pd.Timestamp("2019-01-01"))),
    ls="--",
    lw=1
)

ax.set_ylabel("Daily supplied volume (ML)")
ax.set_xlabel("Reporting date")

ax.set_ylim(650, 2160)

ax.set_xlim(
    float(mdates.date2num(pd.Timestamp("2010-01-01"))),
    float(mdates.date2num(pd.Timestamp("2019-12-31")))
)

for date, label in [
    ("2014-01-01", "Training"),
    ("2018-07-01", "Validation"),
    ("2019-07-01", "Evaluation")
]:
    ax.text(
        float(mdates.date2num(pd.Timestamp(date))),
        2070,
        label,
        ha="center",
        fontsize=9
    )

ax.xaxis.set_major_locator(mdates.YearLocator(2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

finish(fig, ax, "historical_supply.png")


# Figure: Monthly Seasonality

fig, ax = plt.subplots(figsize=(8, 3.2))

m = t.groupby(training_dates.month).mean()

ax.bar(np.arange(1, 13), m.to_numpy(dtype=float), color="#C47B32")

ax.set_xticks(
    np.arange(1, 13),
    [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]
)

ax.set_ylabel("Mean daily volume (ML)")
ax.set_xlabel("Month")
ax.set_ylim(0, 1400)

finish(fig, ax, "monthly_seasonality.png")


# Figure: Weekly Seasonality

fig, ax = plt.subplots(figsize=(8, 3.2))

w = t.groupby(training_dates.day_of_week).mean()

ax.bar(np.arange(7), w.to_numpy(dtype=float), color="#8CCDC9")

ax.set_xticks(
    np.arange(7),
    ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
)

ax.set_ylabel("Mean daily volume (ML)")
ax.set_xlabel("Weekday")
ax.set_ylim(0, 1250)

finish(fig, ax, "weekday_seasonality.png")


# Figure: Autocorrelation Function (ACF)

fig, ax = plt.subplots(figsize=(8, 3.2))

# Sample autocorrelation
centered = t.to_numpy(dtype=float) - t.mean()
denominator = np.dot(centered, centered)
if denominator <= 0:
    raise ValueError("Autocorrelation requires a non-constant training series.")

r = np.array([
    1.0 if k == 0 else np.dot(centered[k:], centered[:-k]) / denominator
    for k in range(29)
])

ks = np.arange(1, 29)

markerline, stemlines, baseline = ax.stem(ks, r[1:], basefmt=" ")
plt.setp(markerline, color="#A64B4B")
plt.setp(stemlines, color="#A64B4B")
ax.axhline(0, lw=0.8, color="#666666")

ax.set_xticks([1, 3, 7, 14, 21, 28])
ax.set_ylim(0, 1)

ax.set_xlabel("Lag (days)")
ax.set_ylabel("Sample autocorrelation")

finish(fig, ax, "training_acf.png")

# Figure: Distribution of Daily Bulk Supplied-Water Volume

bin_edges = np.arange(750.0, 2000.0 + 50.0, 50.0)
histogram_counts, checked_edges = np.histogram(values, bins=bin_edges)
if int(histogram_counts.sum()) != len(values):
    raise ValueError("The histogram must include every observed reporting day.")

plt.rcParams.update({
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})
fig, ax = plt.subplots(figsize=(8.4, 4.2))
drawn_counts, drawn_edges, _ = ax.hist(
    values,
    bins=bin_edges.tolist(),
    color="#356859",
    edgecolor="white",
    linewidth=0.7,
    zorder=3,
)
if not np.array_equal(drawn_counts, histogram_counts):
    raise AssertionError("Rendered histogram counts do not match the exported bins.")

mean_volume = float(np.mean(values))
median_volume = float(np.median(values))
ax.axvline(
    mean_volume, color="#334E68", linestyle="--", linewidth=1.4,
    label=f"Mean: {mean_volume:,.2f} ML", zorder=4,
)
ax.axvline(
    median_volume, color="#C47B32", linestyle=":", linewidth=1.7,
    label=f"Median: {median_volume:,.2f} ML", zorder=4,
)
ax.set_title(
    "Distribution of daily bulk supplied-water volume",
    fontsize=12, fontweight="bold", pad=30,
)
ax.text(
    0.5, 1.025,
    f"Melbourne Water, 2010-2019 (n = {len(values):,}; bin width = 50 ML)",
    ha="center", va="bottom", transform=ax.transAxes, fontsize=9.5,
    color="#444444",
)
ax.set_xlabel("Daily bulk supplied-water volume (ML)")
ax.set_ylabel("Number of reporting days")
ax.set_xlim(bin_edges[0], bin_edges[-1])
ax.set_ylim(0, 600)
ax.set_xticks(np.arange(800, 2001, 200))
ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
ax.yaxis.set_major_locator(mticker.MultipleLocator(100))
ax.set_axisbelow(True)
ax.grid(axis="y", alpha=0.22)
ax.legend(loc="upper right", frameon=False, fontsize=10)
finish(fig, ax, "bulk_supply_histogram.png")