import type { RunAggregateDto } from "@/types/run";

interface ComparisonOverviewProps {
  baseline: RunAggregateDto;
  comparison: RunAggregateDto;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function formatCost(value: number | null): string {
  if (!isFiniteNumber(value)) return "Not available";
  return new Intl.NumberFormat("en-AU", {
    style: "currency",
    currency: "AUD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value);
}

function CostPanel({
  title,
  value,
  variant,
  changeLabel,
  changeTone,
}: {
  title: string;
  value: number | null;
  variant: "baseline" | "comparison";
  changeLabel?: string;
  changeTone?: string;
}) {
  return (
    <div className={`min-w-0 rounded-2xl p-5 sm:p-7 ${variant === "baseline" ? "bg-[#edf2f9]" : "bg-[#e8f6f6]"}`}>
      <p className="text-sm font-medium text-ink-muted sm:text-base">{title}</p>
      <p className="mt-3 break-words text-3xl font-semibold tracking-tight text-ink tabular-nums sm:text-4xl">
        {formatCost(value)}
      </p>
      {changeLabel ? (
        <p className={`mt-4 text-sm font-semibold sm:text-base ${changeTone ?? "text-ink-muted"}`}>
          {changeLabel}
        </p>
      ) : null}
    </div>
  );
}

export function ComparisonOverview({ baseline, comparison }: ComparisonOverviewProps) {
  const baselineRaw = baseline.milpOutput?.totalCost;
  const comparisonRaw = comparison.milpOutput?.totalCost;
  const baselineCost = isFiniteNumber(baselineRaw) ? baselineRaw : null;
  const comparisonCost = isFiniteNumber(comparisonRaw) ? comparisonRaw : null;

  const difference =
    baselineCost !== null && comparisonCost !== null
      ? comparisonCost - baselineCost
      : null;
  const percentageChange =
    difference !== null && baselineCost !== null && baselineCost !== 0
      ? (difference / Math.abs(baselineCost)) * 100
      : null;
  const relativePercentage =
    baselineCost !== null &&
    comparisonCost !== null &&
    baselineCost > 0 &&
    comparisonCost >= 0
      ? (comparisonCost / baselineCost) * 100
      : null;
  const barWidth =
    relativePercentage === null
      ? null
      : Math.min(Math.max(relativePercentage, 0), 100);

  let changeLabel: string | undefined;
  let changeTone = "text-ink-muted";
  if (difference !== null && percentageChange !== null) {
    if (difference < 0) {
      changeLabel = `↓ ${Math.abs(percentageChange).toFixed(1)}% lower`;
      changeTone = "text-success";
    } else if (difference > 0) {
      changeLabel = `↑ ${percentageChange.toFixed(1)}% higher`;
      changeTone = "text-danger";
    } else {
      changeLabel = "No cost difference";
    }
  }

  const differenceLabel =
    difference === null
      ? "Not available"
      : difference < 0
        ? `−${formatCost(Math.abs(difference))}`
        : difference > 0
          ? `+${formatCost(difference)}`
          : formatCost(0);
  const differenceTone =
    difference !== null && difference < 0
      ? "text-success"
      : difference !== null && difference > 0
        ? "text-danger"
        : "text-ink";
  const mismatch =
    baseline.milpOutput?.costReconciles === false ||
    comparison.milpOutput?.costReconciles === false;

  return (
    <section aria-labelledby="comparison-overview-heading" className="rounded-2xl border border-border bg-surface p-5 sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="comparison-overview-heading" className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">
          Comparison overview
        </h2>
        <span className="rounded-full bg-success-soft px-3 py-1.5 text-xs font-semibold text-success">
          Actual run data
        </span>
      </div>

      <div className="mt-6 grid min-w-0 gap-4 md:grid-cols-2">
        <CostPanel title="Baseline cost" value={baselineCost} variant="baseline" />
        <CostPanel title="Comparison cost" value={comparisonCost} variant="comparison" changeLabel={changeLabel} changeTone={changeTone} />
      </div>

      <div className="mt-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-lg font-semibold tracking-tight text-ink sm:text-xl">Total cost difference</h3>
          <p className={`text-xl font-semibold tabular-nums sm:text-2xl ${differenceTone}`}>{differenceLabel}</p>
        </div>
        <div
          className="mt-4 h-3 w-full overflow-hidden rounded-full bg-surface-sunken"
          role="img"
          aria-label={relativePercentage === null ? "Relative cost comparison is unavailable" : `Comparison cost is ${relativePercentage.toFixed(1)} percent of baseline cost`}
        >
          {barWidth !== null ? (
            <div className="h-full rounded-full bg-[#17b7c1] transition-all duration-700 ease-out" style={{ width: `${barWidth}%` }} />
          ) : null}
        </div>
        <p className="mt-3 text-sm text-ink-muted sm:text-base">
          {relativePercentage !== null
            ? `Comparison run is ${relativePercentage.toFixed(1)}% of the baseline cost.`
            : "Relative cost comparison is unavailable because cost data is missing or the baseline cost is zero."}
        </p>
        {relativePercentage !== null && relativePercentage > 100 ? (
          <p className="mt-1 text-xs text-ink-faint">The bar is capped at 100% for display. The exact increase is shown above.</p>
        ) : null}
        {mismatch ? (
          <p className="mt-4 rounded-lg border border-warning/30 bg-warning-soft px-4 py-3 text-sm text-warning">
            Cost reconciliation warning: at least one run reports a mismatch between reconstructed cost and solver objective. Treat this comparison as provisional.
          </p>
        ) : null}
      </div>
    </section>
  );
}
