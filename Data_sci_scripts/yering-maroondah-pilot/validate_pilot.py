"""Read-only Task 24 snapshot checks. Run from the pilot directory."""

import argparse
import csv
import math
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

from openpyxl import load_workbook

BOOK = Path(__file__).with_name("task24_yering_maroondah_pilot_inventory.xlsx")
DAYS = [(date(2003, 2, 7) + timedelta(days=i)).isoformat() for i in range(574)]
PH = "yering_ph_screened_daily_median"
NTU = "yering_turbidity_screened_daily_median_ntu"
FIELDS = [
    "yering_ph_screened_n",
    PH,
    "yering_turbidity_original_n",
    "yering_turbidity_negative_n",
    "yering_turbidity_code161_n",
    "yering_turbidity_screened_n",
    NTU,
]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(value):
    if value is None or value == "":
        return None
    result = float(value)
    check(math.isfinite(result), f"Non-finite value: {value}")
    return result


def rows(sheet):
    data = iter(sheet.values)
    keys = next(data)
    return [dict(zip(keys, row)) for row in data if any(x is not None for x in row)]


def index(records, key):
    result = {}
    for row in records:
        k = key(row)
        check(k not in result, f"Duplicate key: {k}")
        result[k] = row
    return result


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


# Provisional review thresholds, independent of model limits.
STEP_RULES = {
    "Turbidity": ("NTU", 100, "TURBIDITY_STEP_REVIEW"),
    "pH": ("pH units", 0.20, "PH_STEP_REVIEW"),
}
FLAG_FILE = Path("my_results/yering_quality_flags.csv")


def step_flags(parameter, points):
    """Compare adjacent observations within one parameter, without bridging gaps."""
    unit, threshold, label = STEP_RULES[parameter]
    eligible = 0
    flags = []
    ordered = sorted(points)
    for (start, a, ca), (end, b, cb) in zip(ordered, ordered[1:]):
        if end - start != timedelta(minutes=15):
            continue
        if parameter == "Turbidity" and (min(a, b) < 0 or "161" in (ca, cb)):
            continue
        if parameter == "pH" and not (0 <= a <= 14 and 0 <= b <= 14):
            continue
        eligible += 1
        # Compare recorded decimals exactly, including a change of precisely 0.20.
        delta = Decimal(str(b)) - Decimal(str(a))
        if abs(delta) >= Decimal(str(threshold)):
            flags.append(
                (
                    "229147",
                    parameter,
                    unit,
                    start.isoformat(),
                    end.isoformat(),
                    a,
                    b,
                    delta,
                    ca,
                    cb,
                    threshold,
                    label,
                )
            )
    return eligible, flags


def write_step_flags(points):
    flags = []
    for parameter in STEP_RULES:
        eligible, rows = step_flags(parameter, points[parameter])
        print(f"{parameter}: {len(rows)} flags from {eligible:,} eligible 15-minute pairs.")
        flags.extend(rows)
    FLAG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with FLAG_FILE.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "station_id",
                "parameter",
                "unit",
                "start",
                "end",
                "before",
                "after",
                "change",
                "start_code",
                "end_code",
                "threshold",
                "flag",
            ]
        )
        writer.writerows(sorted(flags, key=lambda row: row[4]))
    print(f"{len(flags)} pairs for review in {FLAG_FILE}. Flags do not remove readings.")


def raw_check(records, daily):
    points = defaultdict(list)
    grouped = defaultdict(list)
    seen = set()
    for row in records:
        param = row["parameter"]
        stamp = datetime.fromisoformat(row["datetime"])
        day = stamp.date().isoformat()
        key = (row["station_id"], stamp, param)
        check(key not in seen, f"Duplicate raw measurement: {key}")
        seen.add(key)
        check(key[0] == "229147" and day in daily, f"Unexpected station or date: {key}")
        check(
            param in ("pH", "Turbidity") and row["unit"] == {"pH": "pH", "Turbidity": "NTU"}[param],
            f"Bad unit: {key}",
        )
        value = number(row["value"])
        check(value is not None, f"Missing raw value: {key}")
        points[param].append((stamp, value, row["quality_code"].strip()))
        grouped[day, param].append((value, row["quality_code"].strip()))
    for day in DAYS:
        ph = [v for v, _ in grouped[day, "pH"] if 0 <= v <= 14]
        turb = grouped[day, "Turbidity"]
        debris = [v for v, code in turb if code == "161"]
        check(all(v == 0 for v in debris), f"Review nonzero code 161 on {day}")
        kept = [v for v, code in turb if v >= 0 and code != "161"]
        actual = [
            len(ph),
            median(ph) if ph else None,
            len(turb),
            sum(v < 0 for v, _ in turb),
            len(debris),
            len(kept),
            median(kept) if kept else None,
        ]
        for field, value in zip(FIELDS, actual):
            saved = daily[day][field]
            check(
                value == saved
                or (
                    None not in (value, saved)
                    and math.isclose(value, saved, rel_tol=0, abs_tol=1e-8)
                ),
                f"{day} {field}: raw {value}, workbook {saved}",
            )
    write_step_flags(points)
    print(f"Raw Yering: {len(seen):,} unique readings. All 574 daily rows match.")


def reservoir_check(wb, extract):
    def key(r):
        return str(r["date"])[:10], r["measure"], r["source"]

    series = {
        ("storage", "Maroondah"): "maroondah_storage_ml",
        ("storage", "Sugarloaf"): "sugarloaf_storage_ml",
        ("inflow", "Maroondah"): "maroondah_inflow_ml_per_day",
        ("bulk", "System"): "melbourne_system_bulk_supply_ml_per_day",
    }
    long = index(rows(wb["Reservoir Daily"]), key)
    wide = index(rows(wb["Daily Co-Dated"]), lambda r: str(r["date"])[:10])
    check(set(wide) == set(DAYS) and len(long) == 2296, "Reservoir coverage changed")
    original = index(read_csv(extract), key) if extract else None
    if original is not None:
        check(original.keys() == long.keys(), "Reservoir extract keys differ")
    for day in DAYS:
        for (measure, source), field in series.items():
            k = day, measure, source
            row = long[k]
            unit = "ML" if measure == "storage" else "ML/day (daily total)"
            value = number(row["value"])
            check(
                row["unit"] == unit and value is not None and number(wide[day][field]) == value,
                f"Reservoir mismatch: {k}",
            )
            if original is not None:
                check(
                    number(original[k]["value"]) == value and original[k]["unit"] == unit,
                    f"Extract mismatch: {k}",
                )
    print("2,296 reservoir and supply values agree across workbook sheets.")
    print("Reservoir CSV matched." if extract else "Reservoir CSV check skipped.")


DAILY_FLAGS = Path("my_results/yering_daily_range_flags.csv")


def review_daily_ranges(summary, daily):
    """Rank daily ranges within each parameter. Never infer measurement order."""
    check(set(summary) == set(DAYS), "Unexpected Yering Daily Quality dates")
    flags = []
    for parameter, unit, low, high, field in [
        ("Turbidity", "NTU", "turbidity_min_ntu", "turbidity_max_ntu", NTU),
        ("pH", "pH units", "ph_min", "ph_max", PH),
    ]:
        samples = []
        for day in DAYS:
            r, qc = summary[day], daily[day]
            check(str(r["station_id"]) == "229147", f"Unexpected station on {day}")
            if parameter == "Turbidity" and (qc[FIELDS[3]] or qc[FIELDS[4]]):
                continue  # The original extrema may include excluded readings.
            count = qc[FIELDS[5] if parameter == "Turbidity" else FIELDS[0]]
            if count < 2 or r[low] is None or r[high] is None:
                continue
            lo, hi = Decimal(str(r[low])), Decimal(str(r[high]))
            check(lo <= Decimal(str(qc[field])) <= hi, f"Check {parameter} range on {day}")
            samples.append((day, lo, hi, hi - lo, int(count)))
        check(samples, f"No usable {parameter} ranges")
        cutoff = sorted(s[3] for s in samples)[math.ceil(0.99 * len(samples)) - 1]
        selected = [s for s in samples if s[3] >= cutoff and s[3] > 0]
        print(
            f"{parameter}: {len(selected)} of {len(samples)} daily ranges flagged "
            f"(99th percentile {cutoff} {unit})."
        )
        for day, lo, hi, spread, count in selected:
            flags.append(
                (
                    day,
                    "229147",
                    parameter,
                    unit,
                    lo,
                    hi,
                    spread,
                    count,
                    cutoff,
                    "DAILY_RANGE_REVIEW",
                )
            )
    DAILY_FLAGS.parent.mkdir(parents=True, exist_ok=True)
    with DAILY_FLAGS.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "date",
                "station_id",
                "parameter",
                "unit",
                "minimum",
                "maximum",
                "range",
                "observations",
                "p99",
                "flag",
            ]
        )
        writer.writerows(sorted(flags))
    print(f"{len(flags)} daily flags on {len(set(x[0] for x in flags))} dates. See {DAILY_FLAGS}.")


def validate(book=BOOK, raw=None, reservoir=None):
    wb = load_workbook(book, read_only=True, data_only=True)
    try:
        candidates = index(rows(wb["Source Candidates"]), lambda r: r["source_id"])
        y = candidates["pilot_yarra_yering_candidate"]
        m = candidates["pilot_maroondah_candidate"]
        check(
            str(y["historical_reference_station_id"]) == "229147"
            and m["historical_reference_station_id"] is None,
            "Station mapping changed",
        )
        for r in (y, m):
            check(str(r["model_ready"]).lower() == "false", "Review model readiness")
        ref = list(wb["Maroondah Aqueduct Reference"].values)[1:4]
        check(
            [(r[0], number(r[1]), r[2]) for r in ref]
            == [
                ("pH", 7.4, "pH units"),
                ("Turbidity", 2.8, "NTU"),
                ("Alkalinity", 23, "mg/L as CaCO₃"),
            ],
            "Check aqueduct values or units",
        )
        network = {r[0]: (r[1], r[2]) for r in wb["Pilot Simulation"].values}
        for name, value in zip(
            (
                "Yering → Winneke limit",
                "Maroondah → Winneke limit",
                "Winneke processing limit",
                "Winneke → Zone A limit",
                "Winneke → Zone B limit",
                "Zone A demand",
                "Zone B demand",
            ),
            (70, 60, 120, 60, 50, 55, 45),
        ):
            check(network[name] == (value, "ML/day"), f"Check assumption: {name}")
        reservoir_check(wb, reservoir)
        summary = index(rows(wb["Yering Daily Quality"]), lambda r: str(r["date"])[:10])
        daily = index(rows(wb["Yering QC Daily"]), lambda r: str(r["date"])[:10])
    finally:
        wb.close()
    check(set(daily) == set(DAYS), "Missing or unexpected pilot dates")
    for day, r in daily.items():
        for field in FIELDS:
            r[field] = number(r[field])
        p, ph, total, neg, code, n, turb = (r[f] for f in FIELDS)
        check(
            all(v is not None and v >= 0 and v.is_integer() for v in (p, total, neg, code, n))
            and total == neg + code + n,
            f"Check counts on {day}",
        )
        check(
            (p == 0) == (ph is None)
            and (n == 0) == (turb is None)
            and (ph is None or 0 <= ph <= 14)
            and (turb is None or turb >= 0),
            f"Check screened medians on {day}",
        )
    for f, count, mid in [(PH, 560, 7.14), (NTU, 548, 19.60)]:
        values = [r[f] for r in daily.values() if r[f] is not None]
        check(len(values) == count and math.isclose(median(values), mid), f"Check {f}")
        print(f"{f}: {count} days, median {mid:.2f}")
    check(
        [sum(r[f] for r in daily.values()) for f in FIELDS[3:5]] == [12, 1753],
        "Unexpected exclusions",
    )
    if raw:
        raw_check(read_csv(raw), daily)
    else:
        print("Optional 15-minute check skipped. Running the workbook daily range check.")
    review_daily_ranges(summary, daily)
    return daily


def best_inlet(turb):
    """At 100 ML/day demand the allowed Yering share runs from 40% to 70%."""
    return min((x * turb + (100 - x) * 2.8) / 100 for x in (40, 70))


def status(ph, turb, limit):
    if ph is None or turb is None:
        return "SKIPPED"
    minimum = best_inlet(turb)
    return "FEASIBLE" if minimum <= limit + 1e-9 else "INFEASIBLE"


def compare(daily):
    for limit, optimal in [(10000, 534), (100, 534), (12, 355)]:
        counts = Counter(status(r[PH], r[NTU], limit) for r in daily.values())
        check(
            counts == Counter(FEASIBLE=optimal, INFEASIBLE=534 - optimal, SKIPPED=40),
            f"Unexpected {limit} NTU counts: {counts}",
        )
        print(f"{limit} NTU: {optimal} feasible, {534-optimal} infeasible, 40 skipped")
    audit = Path("my_results/inlet_audit.csv")
    audit.parent.mkdir(parents=True, exist_ok=True)
    with audit.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "date",
                "yering_ph",
                "yering_ntu",
                "missing_inputs",
                "minimum_inlet_ntu",
                "limit_10000",
                "limit_100",
                "limit_12",
            ]
        )
        for day in DAYS:
            ph, t = daily[day][PH], daily[day][NTU]
            missing = ", ".join(k for k, v in [("pH", ph), ("turbidity", t)] if v is None)
            writer.writerow(
                [
                    day,
                    ph,
                    t,
                    missing,
                    None if missing else round(best_inlet(t), 6),
                    *(status(ph, t, limit) for limit in (10000, 100, 12)),
                ]
            )
    day = "2004-04-19"
    ph = daily[day][PH]
    check(ph is not None and daily[day][NTU] is None, "Review missing-day example")
    fill = median(r[NTU] for r in daily.values() if r[NTU] is not None)
    print(f"{day}: skipped. With assumed {fill:.2f} NTU: {status(ph, fill, 12)} at 12 NTU.")
    return day, ph, fill


def seasonal_summary(daily):
    seasons = ["Summer", "Autumn", "Winter", "Spring"]

    def midpoint(values):
        return median([Decimal(str(v)) for v in values if v is not None]).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    seasonal = []
    for i, season in enumerate(seasons):
        rows = [daily[d] for d in DAYS if int(d[5:7]) % 12 // 3 == i]
        states = Counter(status(r[PH], r[NTU], 12) for r in rows)
        unknown = set(states) - {"FEASIBLE", "INFEASIBLE", "SKIPPED"}
        if unknown:
            raise ValueError(
                f"{season}: unexpected statuses {dict(states)}. Check the helper version and rerun from the first cell."
            )
        tested = states["FEASIBLE"] + states["INFEASIBLE"]
        check(tested > 0, f"No complete dates in {season}")
        seasonal.append(
            [
                season,
                len(rows),
                midpoint(r[NTU] for r in rows),
                midpoint(r[PH] for r in rows),
                states["FEASIBLE"],
                states["INFEASIBLE"],
                states["SKIPPED"],
                round(100 * states["INFEASIBLE"] / tested, 1),
            ]
        )

    totals = [sum(row[col] for row in seasonal) for col in (1, 4, 5, 6)]
    expected = [574, 355, 179, 40]
    print("Seasonal totals [dates, feasible, infeasible, skipped]:", totals)
    if totals != expected:
        raise ValueError(
            f"Seasonal totals {totals} differ from {expected}. Check the workbook and helper paths printed above."
        )
    out = Path("my_results")
    out.mkdir(exist_ok=True, parents=True)
    headers = [
        "Season",
        "Days",
        "Median NTU",
        "Median pH",
        "Feasible",
        "Infeasible",
        "Skipped",
        "Infeasible %",
    ]
    with (out / "seasonal_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows([headers] + seasonal)

    return headers, seasonal


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Optional full Yering extract")
    parser.add_argument("--reservoir", type=Path, help="Optional reservoir extract")
    args = parser.parse_args()
    data = validate(raw=args.raw, reservoir=args.reservoir)
    compare(data)
    seasonal_summary(data)
