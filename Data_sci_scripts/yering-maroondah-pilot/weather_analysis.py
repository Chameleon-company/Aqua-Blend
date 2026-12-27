"""Historical pilot only. Place beside validate_pilot.py. No new dependencies."""

from datetime import date, timedelta
from statistics import median
from collections import Counter
from pathlib import Path
from urllib.request import urlopen
from calendar import monthrange
import csv
import math
from openpyxl import load_workbook
from validate_pilot import validate, DAYS, NTU, PH, BOOK, status

BASE = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/"
OUT = Path("my_results/weather")


def station(code):
    file = OUT / (code + ".dly")
    if not file.exists():
        with urlopen(BASE + file.name, timeout=90) as response:
            data = response.read()
        if not data.startswith(code.encode()):
            raise ValueError("Invalid NOAA response")
        file.write_bytes(data)
    values = {}
    for row in file.read_text(encoding="ascii").splitlines():
        if row[:11] != code:
            raise ValueError("Wrong station")
        y, m, var = int(row[11:15]), int(row[15:17]), row[17:21]
        if y not in (2003, 2004) or var not in ("PRCP", "TMAX", "TMIN"):
            continue
        for i in range(monthrange(y, m)[1]):
            day = date(y, m, i + 1)
            if not date(2003, 1, 31) <= day <= date(2004, 9, 2):
                continue
            j = 21 + i * 8
            value = int(row[j : j + 5])
            measure, quality = row[j + 5 : j + 7]
            if value == -9999 or quality.strip() or measure.strip():
                continue
            if (day, var) in values:
                raise ValueError("Duplicate observation")
            values[day, var] = value / 10
    if not any(var == "PRCP" for _, var in values):
        raise ValueError(f"No usable rainfall in {file}")
    print(code, "usable observations:", dict(Counter(v for _, v in values)))
    return values


def rank(values):
    counts = Counter(values)
    table = {}
    previous = 0
    for v, n in sorted(counts.items()):
        table[v] = previous + (n + 1) / 2
        previous += n
    return [table[x] for x in values]


def correlation(records, a, b):
    pairs = [(r[a], r[b]) for r in records if None not in (r[a], r[b])]
    n = len(pairs)
    if n < 3:
        return n, None
    x, y = [rank(col) for col in zip(*pairs)]
    mid = (n + 1) / 2
    denom = math.sqrt(sum((v - mid) ** 2 for v in x) * sum((v - mid) ** 2 for v in y))
    return n, sum((u - mid) * (v - mid) for u, v in zip(x, y)) / denom if denom else None


def analyse(daily=None):
    OUT.mkdir(exist_ok=True, parents=True)
    if daily is None:
        daily = validate()
    cold = station("ASN00086383")
    weir = station("ASN00086070")
    wb = load_workbook(BOOK, read_only=True, data_only=True)
    inflow = {
        str(r[0])[:10]: float(r[3])
        for r in wb["Reservoir Daily"].values
        if r[1:3] == ("inflow", "Maroondah") and r[3] is not None
    }
    wb.close()
    records = []
    for d in DAYS:
        day = date.fromisoformat(d)
        t, ph = daily[d][NTU], daily[d][PH]
        row = dict(
            date=d,
            season=("Summer", "Autumn", "Winter", "Spring")[day.month % 12 // 3],
            yering_ntu=t,
            yering_ph=ph,
            maroondah_inflow_ml_day=inflow.get(d),
            cold_max_c=cold.get((day, "TMAX")),
            cold_min_c=cold.get((day, "TMIN")),
            inlet_12=status(ph, t, 12),
        )
        for name, site in [("cold", cold), ("weir", weir)]:
            lags = [site.get((day - timedelta(days=i), "PRCP")) for i in range(8)]
            for i, v in enumerate(lags):
                row[f"{name}_lag{i}_mm"] = v
            for width in [3, 7]:
                window = lags[1 : width + 1]
                row[f"{name}_prior{width}_mm"] = None if None in window else round(sum(window), 1)
        records.append(row)
    result = []
    for a, b in [("cold", "yering_ntu"), ("weir", "maroondah_inflow_ml_day")]:
        for x in [f"{a}_lag{i}_mm" for i in range(8)] + [f"{a}_prior{i}_mm" for i in (3, 7)]:
            result.append((x, b, *correlation(records, x, b)))
    for x in ["cold_max_c", "cold_min_c"]:
        for y in ["yering_ph", "yering_ntu"]:
            result.append((x, y, *correlation(records, x, y)))
    for season in ("Summer", "Autumn", "Winter", "Spring"):
        selected = [r for r in records if r["season"] == season]
        result.append(
            (
                "cold_prior3_mm_" + season,
                "yering_ntu",
                *correlation(selected, "cold_prior3_mm", "yering_ntu"),
            )
        )
    with (OUT / "correlations.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["weather", "response", "pairs", "spearman_rho"])
        writer.writerows(result)
    with (OUT / "matched_days.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    groups = []
    for name, match in [
        ("0 mm", lambda x: x == 0),
        (">0 to <10 mm", lambda x: 0 < x < 10),
        ("10 to <20 mm", lambda x: 10 <= x < 20),
        ("20+ mm", lambda x: x >= 20),
    ]:
        selected = [
            r for r in records if r["cold_prior3_mm"] is not None and match(r["cold_prior3_mm"])
        ]
        turb = [r["yering_ntu"] for r in selected if r["yering_ntu"] is not None]
        counts = Counter(r["inlet_12"] for r in selected)
        groups.append(
            [
                name,
                len(selected),
                len(turb),
                median(turb) if turb else None,
                counts["FEASIBLE"],
                counts["INFEASIBLE"],
                counts["SKIPPED"],
            ]
        )
    with (OUT / "rain_groups.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "prior_3_days",
                "days",
                "turbidity_days",
                "median_ntu",
                "feasible",
                "infeasible",
                "skipped",
            ]
        )
        writer.writerows(groups)
    print("Days without complete prior rain:", len(records) - sum(r[1] for r in groups))
    print("Rain group | dates | turbidity dates | median NTU | feasible | infeasible | skipped")
    for row in groups:
        print(*row)
    return records, result, groups


def plot(groups):
    import matplotlib.pyplot as plt

    labels = ["0", ">0 to <10", "10 to <20", "20+"]
    navy = "#15344a"
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6))
    fig.subplots_adjust(left=0.13, right=0.97, top=0.69, bottom=0.28, wspace=0.27)
    fig.text(
        0.045, 0.9, "YERING GORGE     /     7 FEB 2003 – 2 SEP 2004", color="#00756c", weight="bold"
    )
    fig.text(
        0.045,
        0.81,
        "Three-day rainfall and blending feasibility",
        fontsize=21,
        weight="bold",
        color=navy,
    )
    for i, (ax, title, xmax) in enumerate(
        zip(axes, ["Median Yering turbidity (NTU)", "Infeasible blends at 12 NTU"], [52, 95])
    ):
        ax.set_title(title, loc="left", color=navy, weight="bold", fontsize=12, pad=14)
        for y, (_, _, n, mid, f, b, _) in enumerate(groups):
            value = mid if i == 0 else (100 * b / (f + b) if f + b else None)
            if value is None:
                continue
            label = (
                f"{mid:.2f}".rstrip("0").rstrip(".") + f"  (n={n})"
                if i == 0
                else f"{value:.1f}%  ({b}/{b+f})"
            )
            ax.barh(y, value, color=("#07796c", "#316695")[i], height=0.54)
            ax.text(value + 1, y, label, va="center", color=navy, fontsize=10)
        ax.set_xlim(0, xmax)
        ax.set_yticks(range(4), labels if i == 0 else [""] * 4)
        ax.invert_yaxis()
        ax.set_xticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=9, labelcolor=navy)
    fig.text(
        0.045,
        0.19,
        "Rows group dates by total Coldstream rainfall (mm) over the three preceding observation dates.",
        color=navy,
    )
    missing = len(DAYS) - sum(r[1] for r in groups)
    n_turb = sum(r[2] for r in groups)
    n_blend = sum(r[4] + r[5] for r in groups)
    fig.text(
        0.045,
        0.12,
        f"{missing} dates lack complete rain data. Turbidity uses {n_turb} dates. Blending uses {n_blend} dates with both inputs.",
        color=navy,
    )
    fig.text(
        0.045,
        0.05,
        "Sources: NOAA GHCN-Daily ASN00086383 and WMIS 229147. Historical pilot with assumed capacity and fixed Maroondah proxy.",
        fontsize=9,
        color="#476071",
    )
    path = OUT / "rainfall_and_blending.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


if __name__ == "__main__":
    _, results, groups = analyse()
    for record in results:
        print(*record)
    print("Chart:", plot(groups).resolve())
