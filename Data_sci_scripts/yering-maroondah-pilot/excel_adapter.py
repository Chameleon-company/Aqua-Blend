"""Run an inline AquaBlend test using the pilot workbook and the MILP checkout."""

import argparse
import csv
import json
import math
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from types import ModuleType

from openpyxl import load_workbook

YERING = "pilot_yarra_yering_candidate"
MAROONDAH = "pilot_maroondah_candidate"
WORKBOOK_NAME = "task24_yering_maroondah_pilot_inventory.xlsx"
SCENARIO = "C1_yering_cheaper"
PH_COLUMN = "yering_ph_screened_daily_median"
TURBIDITY_COLUMN = "yering_turbidity_screened_daily_median_ntu"


def number(value, label):
    try:
        result = float(value)
    except (ValueError, TypeError):
        raise ValueError(f"{label}: expected a numeric value, got {value!r}") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{label}: expected a finite, non-negative value")
    return result


def table(sheet):
    rows = iter(sheet.values)
    headers = next(rows)
    return [dict(zip(headers, row)) for row in rows if row[0] is not None]


def read_inputs(path, quality_case):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        network = {
            str(row[0]): row[1] for row in workbook["Pilot Simulation"].values if row[0]
        }
        settings = {
            key: number(network[key], key)
            for key in (
                "Yering → Winneke limit", "Maroondah → Winneke limit",
                "Winneke processing limit", "Winneke → Zone A limit",
                "Winneke → Zone B limit", "Zone A demand", "Zone B demand",
            )
        }
        draft = {
            row["source_id"]: row for row in table(workbook["Dataset B DRAFT"])
            if row["scenario_id"] == SCENARIO
        }
        if quality_case == "published":
            reference = {row["Parameter"]: row["Reported value"]
                         for row in table(workbook["Maroondah Aqueduct Reference"])}
            for parameter, field in (("pH", "ph_illustrative_or_provisional"),
                                     ("Turbidity", "turbidity_ntu"),
                                     ("Alkalinity", "alkalinity_mg_l_caco3")):
                draft[MAROONDAH][field] = number(reference[parameter], parameter)
        daily = table(workbook["Yering QC Daily"])
        dates = [str(row["date"])[:10] for row in daily]
        if len(dates) != len(set(dates)):
            raise ValueError("Yering QC Daily contains duplicate dates.")
        return settings, draft, daily
    finally:
        workbook.close()


def quality_rule(key, unit, field, minimum, maximum, transform="identity"):
    return {
        "id": key, "name": key, "unit": unit, "source_field": field,
        "min": minimum, "max": maximum, "transform": transform,
        "estimated_field": f"{key}_is_estimated",
        "provenance_field": f"{key}_provenance",
    }


def build_scenario(settings, draft, ph, turbidity, args, day="representative"):
    source_rows = []
    source_links = []
    for source_id, name, source_type, limit_key in (
        (YERING, "Yering Gorge", "river", "Yering → Winneke limit"),
        (MAROONDAH, "Maroondah Reservoir", "reservoir", "Maroondah → Winneke limit"),
    ):
        assumed = draft[source_id]
        yering = source_id == YERING
        source_rows.append({
            "source_id": source_id, "source_name": name, "source_type": source_type,
            "is_active": True, "model_ready": False, "availability_status": "assumed",
            "minimum_withdrawal_ml_per_day": 0,
            "max_available_ml_per_day": settings[limit_key],
            "cost_per_ml": number(assumed["cost_aud_per_ml_HYPOTHETICAL"], f"{name} cost"),
            "representative_ph": ph if yering else number(assumed["ph_illustrative_or_provisional"], "Maroondah pH"),
            "representative_turbidity_ntu": turbidity if yering else number(assumed["turbidity_ntu"], "Maroondah turbidity"),
            "representative_alkalinity_mg_l_caco3": number(assumed["alkalinity_mg_l_caco3"], f"{name} alkalinity"),
            "minimum_withdrawal_is_estimated": True, "max_available_is_estimated": True,
            "cost_is_estimated": True, "alkalinity_is_estimated": True,
            "ph_is_estimated": True, "turbidity_is_estimated": True,
            "minimum_withdrawal_provenance": "Zero minimum assumed for simulation",
            "max_available_provenance": f"Pilot Simulation: synthetic {limit_key}",
            "cost_provenance": f"Dataset B DRAFT: {SCENARIO}, hypothetical",
            "alkalinity_provenance": f"Dataset B DRAFT: {SCENARIO}, hypothetical",
            "ph_provenance": "Yering QC Daily: provisional gauge values" if yering else "Dataset B DRAFT: assumed",
            "turbidity_provenance": "Yering QC Daily: provisional gauge values" if yering else "Dataset B DRAFT: assumed",
        })
        if not yering and args.maroondah_quality == "published":
            for field in ("ph", "turbidity", "alkalinity"):
                source_rows[-1][f"{field}_provenance"] = (
                    "Fan et al. (2001), Table 1, Maroondah Aqueduct raw water. "
                    "Sampling date unknown. Historical sensitivity input."
                )
        source_links.append({
            "source_id": source_id, "plant_id": "winneke", "enabled": True,
            "maximum_flow_ml_per_day": settings[limit_key], "transfer_cost_aud_per_ml": 0,
        })

    zones = []
    zone_links = []
    for letter in ("A", "B"):
        zone_id = "zone_" + letter.lower()
        zones.append({
            "zone_id": zone_id, "name": f"Simulated Zone {letter}",
            "demand_ml_per_day": settings[f"Zone {letter} demand"],
        })
        zone_links.append({
            "plant_id": "winneke", "zone_id": zone_id, "enabled": True,
            "maximum_flow_ml_per_day": settings[f"Winneke → Zone {letter} limit"],
            "transfer_cost_aud_per_ml": 0,
        })
    return {
        "scenario_id": f"yering_maroondah_{day}",
        "scenario_name": f"Yering–Maroondah simulation ({day})",
        "status": "test",
        "description": (
            "Synthetic demand and capacity. Cost and some quality inputs are assumed. "
            "Yering gauge quality is provisional. Routes via Sugarloaf are simplified."
        ),
        "data_source": {"type": "inline", "source_rows": source_rows, "allow_estimated_values": True},
        "validation": {},
        "sources": [
            {"source_id": source_id, "enabled": True, "fixed_activation_cost": 0}
            for source_id in (YERING, MAROONDAH)
        ],
        "network": {
            "plants": [{
                "plant_id": "winneke", "name": "Winneke", "enabled": True,
                "minimum_processing_capacity_ml_per_day": 0,
                "maximum_processing_capacity_ml_per_day": settings["Winneke processing limit"],
                "fixed_activation_cost": 0, "treatment_cost_per_ml": 0,
            }],
            "demand_zones": zones, "source_to_plant_links": source_links,
            "plant_to_zone_links": zone_links,
        },
        "quality_limits": {
            "applies_to": "blend_at_plant_inflow",
            "parameters": {
                "ph": quality_rule("ph", "pH", "representative_ph", 0, 14, "ph_to_hydrogen_ion"),
                "turbidity": quality_rule("turbidity", "NTU", "representative_turbidity_ntu", 0, args.max_turbidity_ntu),
                "alkalinity": quality_rule("alkalinity", "mg/L CaCO3", "representative_alkalinity_mg_l_caco3", args.min_alkalinity, 500),
            },
        },
    }


def run_scenario(document, tempdir):
    from pyomo.opt import TerminationCondition
    from src.data_loader import DataLoadError, load_scenario
    from src.model import solve
    from src.postprocessing import PostprocessingError, postprocess_solution
    from src.preprocessing import PreprocessingError, preprocess_scenario

    result = {"status": "", "yering_ml": None, "maroondah_ml": None, "objective": None, "notes": ""}
    path = tempdir / "scenario.json"
    write_json(path, document)
    try:
        scenario = load_scenario(path, strict=True)
    except DataLoadError as error:
        return dict(result, status="LOAD_FAILED", notes=str(error)), None
    try:
        parameters = preprocess_scenario(scenario, validate_quality_feasibility=False)
    except PreprocessingError as error:
        return dict(result, status="PREPROCESS_FAILED", notes=str(error)), None
    try:
        model, solver_results = solve(parameters)
    except RuntimeError as error:
        return dict(result, status="SOLVE_ERROR", notes=str(error)), None
    termination = solver_results.solver.termination_condition
    try:
        output = postprocess_solution(scenario, parameters, model, solver_results)
    except PostprocessingError as error:
        return dict(result, status="POSTPROCESS_FAILED", notes=str(error)), None
    if termination != TerminationCondition.optimal:
        status = "INFEASIBLE" if termination == TerminationCondition.infeasible else "NON_OPTIMAL"
        return dict(result, status=status, notes=f"HiGHS termination: {termination}"), output
    withdrawals = {source.source_id: source.withdrawal_ml_per_day for source in output.sources}
    return dict(
        result, status="OPTIMAL", yering_ml=withdrawals[YERING],
        maroondah_ml=withdrawals[MAROONDAH], objective=output.solver.objective_value,
    ), output


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False, ensure_ascii=False) + "\n", encoding="utf-8")


def per_day(settings, draft, daily, args, tempdir):
    totals = Counter()
    output_path = args.out / "results_per_day.csv"
    columns = [
        "date", "status", "yering_ml", "maroondah_ml", "total_demand", "objective",
        "yering_ph", "yering_turbidity_ntu", "max_turbidity_ntu", "min_alkalinity_mg_l", "notes",
    ]
    demand = settings["Zone A demand"] + settings["Zone B demand"]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for item in daily:
            day = str(item["date"])[:10]
            inputs = {
                "date": day, "total_demand": demand,
                "max_turbidity_ntu": args.max_turbidity_ntu,
                "min_alkalinity_mg_l": args.min_alkalinity,
            }
            try:
                ph = number(item[PH_COLUMN], "screened Yering pH")
                turbidity = number(item[TURBIDITY_COLUMN], "screened Yering turbidity")
            except ValueError as error:
                result = {"status": "SKIPPED_QC", "notes": str(error)}
            else:
                inputs.update(yering_ph=ph, yering_turbidity_ntu=turbidity)
                document = build_scenario(settings, draft, ph, turbidity, args, day)
                result, _ = run_scenario(document, tempdir)
            totals[result["status"]] += 1
            writer.writerow(inputs | result)
    print(f"Wrote {output_path}\n{json.dumps(dict(totals), indent=2)}")
    return 0 if set(totals) <= {"OPTIMAL", "INFEASIBLE", "SKIPPED_QC"} else 1


def plot_results(results_root, output_dir):
    """Render PNGs from existing results without starting the solver."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    representative_path = results_root / "representative" / "results_representative.json"
    representative = json.loads(representative_path.read_text(encoding="utf-8"))
    if not representative.get("solver", {}).get("is_optimal"):
        raise ValueError(f"{representative_path} needs an optimal representative result.")
    withdrawals = {
        item["source_id"]: item["withdrawal_ml_per_day"] for item in representative["sources"]
    }
    scenarios = []
    calendar = None
    for folder, label in (
        ("daily_baseline", "Broad baseline"),
        ("daily_100_ntu", "100 NTU"),
        ("daily_12_ntu", "12 NTU"),
    ):
        with (results_root / folder / "results_per_day.csv").open(
            newline="", encoding="utf-8"
        ) as handle:
            rows = list(csv.DictReader(handle))
        dates = [date.fromisoformat(row["date"]) for row in rows]
        if not dates or dates != sorted(set(dates)) or (calendar and dates != calendar):
            raise ValueError("The three daily CSVs must contain the same sorted, unique dates.")
        calendar = dates
        limits = {number(row["max_turbidity_ntu"], "Turbidity ceiling") for row in rows}
        if len(limits) != 1:
            raise ValueError(f"{folder} must contain a single turbidity ceiling.")
        ceiling = limits.pop()
        if folder != "daily_baseline":
            label = f"{ceiling:g} NTU"
        scenarios.append((label, rows, Counter(row["status"] for row in rows)))

    output_dir.mkdir(parents=True, exist_ok=True)
    ink, muted, rule, paper = "#142a3f", "#465e72", "#d9e4ec", "#f5f8fb"
    yering_colour, maroondah_colour = "#2c5b9d", "#13796e"
    optimal_colour, failed_colour, skipped_colour = "#13796e", "#ab442f", "#657489"
    footer = "Pilot simulation using screened Yering gauge readings and assumed operating inputs."

    def figure(title, subtitle, size):
        fig = plt.figure(figsize=size, facecolor=paper)
        fig.text(0.075, 0.91, title, color=ink, fontsize=23, weight="bold")
        fig.text(0.075, 0.848, subtitle, color=muted, fontsize=11)
        return fig

    def clean(ax, grid=None):
        ax.set_facecolor("white")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, labelsize=10, colors=muted)
        if grid:
            ax.grid(axis=grid, color=rule, linewidth=0.8)
            ax.set_axisbelow(True)

    def save(fig, name, note):
        fig.text(0.075, 0.085, note, fontsize=9.7, color=ink)
        fig.text(0.075, 0.045, footer, fontsize=9, color=muted)
        fig.savefig(output_dir / name, dpi=200, facecolor=paper)
        plt.close(fig)

    yering, maroondah = withdrawals[YERING], withdrawals[MAROONDAH]
    cost = representative["solver"]["objective_value"]
    zones = representative["demand_zones"]
    delivered = sum(zone["delivered_ml_per_day"] for zone in zones)
    fig = figure("One-day water allocation", "Representative Yering–Maroondah pilot run", (10, 4.6))
    metrics = (
        (0.075, f"{delivered:g} ML", "Delivered to both zones"),
        (0.39, f"AUD {cost:,.0f}", "Source cost for the day"),
        (0.73, str(len(zones)), "Demand zones"),
    )
    for x, value, label in metrics:
        fig.text(x, 0.68, value, fontsize=24, color=ink, weight="bold")
        fig.text(x, 0.616, label, fontsize=10, color=muted)
    ax = fig.add_axes([0.075, 0.31, 0.85, 0.18])
    total = yering + maroondah
    start = 0
    for name, value, colour in (
        ("Yering", yering, yering_colour), ("Maroondah", maroondah, maroondah_colour)
    ):
        if value:
            ax.barh(0, value, left=start, height=1, color=colour)
            if total and value / total >= 0.16:
                ax.text(start + value / 2, 0, f"{name}  {value:g} ML", color="white",
                        va="center", ha="center", fontsize=12, weight="bold")
        start += value
    ax.set(xlim=(0, max(total, 1)), ylim=(-0.5, 0.5))
    ax.set_axis_off()
    if not total or min(yering, maroondah) < total * 0.16:
        fig.text(0.075, 0.245, f"Source split    Yering {yering:g} ML   /   Maroondah {maroondah:g} ML",
                 fontsize=10, color=muted)
    zone_values = "   /   ".join(
        f"{zone['zone_id'].replace('_', ' ').title()} {zone['delivered_ml_per_day']:g} ML" for zone in zones
    )
    save(fig, "01_representative_day.png", f"Delivered by zone    {zone_values}")

    daily_label, daily_rows, _ = scenarios[-1]
    fig = figure("How withdrawals change through the pilot",
                 f"{daily_label} blend ceiling at the plant inlet", (12, 6.5))
    ax = fig.add_axes([0.10, 0.36, 0.825, 0.41])
    status_ax = fig.add_axes([0.10, 0.21, 0.825, 0.07], sharex=ax)
    clean(ax, "y")
    clean(status_ax)
    weekly = {}
    for day, row in zip(calendar, daily_rows):
        monday = day - timedelta(days=day.weekday())
        weekly.setdefault(monday, [])
        if row["status"] == "OPTIMAL":
            weekly[monday].append((float(row["yering_ml"]), float(row["maroondah_ml"])))
    weeks = {week: tuple(map(mean, zip(*values))) for week, values in weekly.items() if values}
    yering_weekly = [v[0] for v in weeks.values()]
    maroondah_weekly = [v[1] for v in weeks.values()]
    ax.bar(weeks.keys(), yering_weekly, width=6, align="edge", color=yering_colour, label="Yering")
    ax.bar(weeks.keys(), maroondah_weekly, bottom=yering_weekly, width=6, align="edge",
           color=maroondah_colour, label="Maroondah")
    ax.set_ylabel("Mean withdrawal (ML/day)", color=ink, labelpad=9)
    ax.set_ylim(bottom=0)
    ax.tick_params(labelbottom=False)
    ax.legend(frameon=False, loc="upper right", ncols=2, bbox_to_anchor=(1, 1.14), labelcolor=ink)
    status_colours = {"OPTIMAL": "#d8efea", "INFEASIBLE": failed_colour, "SKIPPED_QC": skipped_colour}
    status_ax.bar(calendar, [1] * len(calendar), width=1, align="edge",
                  color=[status_colours.get(row["status"], "#73558a") for row in daily_rows])
    status_ax.set(yticks=[], ylabel="Daily status", xlim=(calendar[0], calendar[-1] + timedelta(days=1)))
    locator = mdates.AutoDateLocator(minticks=5, maxticks=8)
    status_ax.xaxis.set_major_locator(locator)
    status_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    status_ax.yaxis.label.set_color(ink)
    from matplotlib.patches import Patch
    status_handles = [
        Patch(facecolor=colour, label=label)
        for colour, label in (("#d8efea", "Optimal"), (failed_colour, "Infeasible"),
                              (skipped_colour, "Missing screened reading"))
    ]
    if any(row["status"] not in status_colours for row in daily_rows):
        status_handles.append(Patch(facecolor="#73558a", label="Other run status"))
    status_ax.legend(handles=status_handles, frameon=False, ncols=len(status_handles),
                     loc="lower right", bbox_to_anchor=(1, 1.07), handlelength=1, labelcolor=ink)
    save(fig, "02_daily_source_split.png",
         "Each bar averages withdrawals over the optimal days in one week. The strip shows every day’s status.")

    strict = scenarios[-1][2]
    failed = strict["INFEASIBLE"]
    solved = strict["OPTIMAL"] + failed
    headline = f"{failed} of {solved} evaluated dates were infeasible at {daily_label}." if solved else "No optimal or infeasible dates in the tightest test."
    fig = figure("Feasibility under three turbidity limits", headline, (10.5, 5.2))
    ax = fig.add_axes([0.21, 0.31, 0.715, 0.44])
    clean(ax, "x")
    statuses = [
        ("OPTIMAL", "Optimal", optimal_colour),
        ("INFEASIBLE", "Infeasible", failed_colour),
        ("SKIPPED_QC", "Missing screened reading", skipped_colour),
    ]
    if any(set(counts) - {code for code, _, _ in statuses} for _, _, counts in scenarios):
        statuses.append(("OTHER", "Other run status", "#73558a"))
    labels = [label for label, _, _ in scenarios]
    offsets = [0] * len(labels)
    for code, label, colour in statuses:
        counts = [
            tally[code] if code != "OTHER" else sum(
                n for status, n in tally.items() if status not in {"OPTIMAL", "INFEASIBLE", "SKIPPED_QC"}
            )
            for _, _, tally in scenarios
        ]
        bars = ax.barh(labels, counts, left=offsets, color=colour, height=0.52, label=label)
        ax.bar_label(bars, labels=[str(n) if n >= 15 else "" for n in counts],
                     label_type="center", color="white", weight="bold", fontsize=12)
        offsets = [offset + count for offset, count in zip(offsets, counts)]
    ax.invert_yaxis()
    ax.set_xlim(0, len(calendar))
    ax.set_xlabel("Number of dates", color=ink)
    ax.legend(loc="upper left", bbox_to_anchor=(-0.18, -0.30), ncols=len(statuses),
              frameon=False, labelcolor=ink)
    save(fig, "03_turbidity_outcomes.png",
         "The turbidity limits are illustrative. Infeasible dates depend on the pilot’s assumed constraints.")
    print(f"Wrote three PNG plots to {output_dir}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--milp-root", type=Path, help="Folder containing model.py directly or under src/")
    parser.add_argument("--workbook", type=Path, default=Path(__file__).with_name(WORKBOOK_NAME))
    parser.add_argument("--maroondah-quality", choices=("baseline", "published"), default="published")
    parser.add_argument("--mode", choices=("representative", "per-day"), default="representative")
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--dump-template", action="store_true", help="Print the actual representative JSON without solving")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--plots", action="store_true", help="Create PNGs from saved results without solving")
    action.add_argument("--run-and-plot", action="store_true", help="Run all four cases and plot the new results")
    parser.add_argument("--results-root", type=Path, default=Path("results"),
                        help="Parent folder containing the representative and all three daily results")
    parser.add_argument("--max-turbidity-ntu", type=float, default=10000)
    parser.add_argument("--min-alkalinity", type=float, default=0)
    parser.add_argument("--demand-ml-per-day", type=float, help="Scale both workbook zone demands proportionally")
    args = parser.parse_args()

    try:
        if args.plots:
            plot_results(args.results_root, args.out / "plots")
            return 0
        args.max_turbidity_ntu = number(args.max_turbidity_ntu, "Turbidity maximum")
        args.min_alkalinity = number(args.min_alkalinity, "Alkalinity minimum")
        if args.min_alkalinity > 500:
            raise ValueError("Alkalinity minimum cannot exceed the test maximum of 500.")
        settings, draft, daily = read_inputs(args.workbook, args.maroondah_quality)
        if args.demand_ml_per_day is not None:
            total = number(args.demand_ml_per_day, "Demand override")
            base = settings["Zone A demand"] + settings["Zone B demand"]
            if base == 0:
                raise ValueError("Cannot scale the workbook's zero total demand.")
            settings["Zone A demand"] *= total / base
            settings["Zone B demand"] *= total / base
        ph = median(number(row[PH_COLUMN], PH_COLUMN) for row in daily if row[PH_COLUMN] not in (None, ""))
        turbidity = median(number(row[TURBIDITY_COLUMN], TURBIDITY_COLUMN) for row in daily if row[TURBIDITY_COLUMN] not in (None, ""))
        document = build_scenario(settings, draft, ph, turbidity, args)
        if args.dump_template:
            print(json.dumps(document, indent=2))
            return 0
        if args.milp_root is None:
            parser.error("--milp-root is required for solving")
        module_root = args.milp_root.resolve()
        if (module_root / "src" / "model.py").is_file():
            sys.path.insert(0, str(module_root))
        elif (module_root / "model.py").is_file():
            # The project's modules use src imports even when copied into one folder.
            package = ModuleType("src")
            package.__path__ = [str(module_root)]
            sys.modules["src"] = package
        else:
            parser.error("--milp-root must point to a folder containing model.py or src/model.py")
        args.out.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as tempdir:
            work = Path(tempdir)
            if args.run_and_plot:
                print("Running representative day…", flush=True)
                if run_representative(document, work, args.out / "representative"):
                    return 1
                for name, ceiling in (
                    ("daily_baseline", args.max_turbidity_ntu),
                    ("daily_100_ntu", 100),
                    ("daily_12_ntu", 12),
                ):
                    print(f"Running {name}…", flush=True)
                    case = argparse.Namespace(**(vars(args) | {
                        "out": args.out / name, "max_turbidity_ntu": ceiling,
                    }))
                    case.out.mkdir(parents=True, exist_ok=True)
                    if per_day(settings, draft, daily, case, work):
                        return 1
                plot_results(args.out, args.out / "plots")
                return 0
            if args.mode == "per-day":
                return per_day(settings, draft, daily, args, work)
            return run_representative(document, work, args.out)
    except (OSError, KeyError, ValueError, ImportError) as error:
        parser.exit(2, f"{type(error).__name__}: {error}\n")


def run_representative(document, work, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "scenario_representative.json", document)
    result, output = run_scenario(document, work)
    path = output_dir / "results_representative.json"
    write_json(path, asdict(output) if output is not None else result)
    print(f"{json.dumps(result, indent=2)}\nWrote {path}", flush=True)
    return 0 if result["status"] == "OPTIMAL" else 1


if __name__ == "__main__":
    sys.exit(main())
