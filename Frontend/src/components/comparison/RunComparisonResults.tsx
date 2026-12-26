"use client";

import type { ReactNode } from "react";
import type { MilpModelOutputDto, RunAggregateDto } from "@/types/run";

import { ComparisonOverview } from "@/components/comparison/ComparisonOverview";
import { Card, CardHeader } from "@/components/ui/Card";
import { Collapsible } from "@/components/ui/Collapsible";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/states/EmptyState";
import { RunInputSnapshot } from "@/components/runs/RunInputSnapshot";
import { RunWorkflowProgress } from "@/components/runs/RunWorkflowProgress";
import { MilpSourceResults } from "@/components/runs/MilpSourceResults";
import { MilpPlantResults } from "@/components/runs/MilpPlantResults";
import { MilpFlowResults } from "@/components/runs/MilpFlowResults";
import { MilpCostBreakdown } from "@/components/runs/MilpCostBreakdown";
import { MilpBindingConstraints } from "@/components/runs/MilpBindingConstraints";

import { asArray, asRecord, pick, pickBoolean, pickNumber, pickString } from "@/utils/jsonAccess";
import {
  formatCurrency,
  formatDateTime,
  formatMlPerDay,
  formatNumber,
  formatSolveTime,
  formatUnit,
} from "@/utils/formatters";
import { getRunStatusMeta } from "@/utils/resultStatus";

interface RunComparisonResultsProps {
  baseline: RunAggregateDto;
  comparison: RunAggregateDto;
}

function ComparisonPair({ baseline, comparison }: { baseline: ReactNode; comparison: ReactNode }) {
  return (
    <div className="grid min-w-0 gap-5 lg:grid-cols-2">
      <div className="min-w-0">{baseline}</div>
      <div className="min-w-0">{comparison}</div>
    </div>
  );
}

function RunHeader({ label, run }: { label: string; run: RunAggregateDto }) {
  const meta = getRunStatusMeta(run.run.status);
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <p className="text-xs font-semibold uppercase tracking-wider text-ink-faint">{label}</p>
      <h3 className="mt-2 break-words text-base font-semibold text-ink">
        {run.run.scenarioName ?? run.run.scenarioId}
      </h3>
      <p className="mt-1 font-mono text-xs text-ink-faint">{run.run.runId}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <StatusPill label={meta.label} tone={meta.tone} />
        {run.run.solverOutcome ? (
          <StatusPill
            label={run.run.solverOutcome}
            tone={run.run.solverOutcome.toLowerCase() === "optimal" ? "success" : "danger"}
          />
        ) : null}
      </div>
      <p className="mt-3 text-xs text-ink-faint">Created {formatDateTime(run.run.createdAt)}</p>
    </div>
  );
}

interface SummaryMetric {
  label: string;
  value: string | number;
}

function SummaryMetricCard({ label, value }: SummaryMetric) {
  return (
    <div className="flex min-h-28 min-w-0 flex-col rounded-xl border border-border bg-surface p-3 sm:p-4">
      <p className="min-h-8 break-words text-[11px] font-medium uppercase leading-4 tracking-wide text-ink-faint sm:text-xs">{label}</p>
      <p className="mt-2 break-words text-lg font-semibold leading-tight text-ink tabular-nums [overflow-wrap:anywhere] sm:text-xl">{value}</p>
    </div>
  );
}

function OptimisationSummaryPanel({ label, run }: { label: string; run: RunAggregateDto }) {
  const output = run.milpOutput;
  if (!output) {
    return (
      <Card>
        <CardHeader title={`${label} Optimisation Summary`} />
        <EmptyState title="MILP output unavailable" description="This run has not produced a usable optimisation output." />
      </Card>
    );
  }

  const statusText =
    output.solverIsOptimal === true
      ? "Optimal"
      : output.solverIsFeasible === false
        ? "Infeasible"
        : output.solverIsFeasible === true
          ? "Feasible"
          : output.solverStatus || "Status unavailable";
  const statusTone =
    output.solverIsOptimal === true || output.solverIsFeasible === true
      ? "success"
      : output.solverIsFeasible === false
        ? "danger"
        : "neutral";

  const metrics: SummaryMetric[] = [
    { label: "Solve time", value: formatSolveTime(output.solveTimeMs ?? run.run.solveTimeMs) },
    { label: "Objective value", value: formatCurrency(output.solverObjectiveValue ?? run.run.objectiveValue) },
    { label: "Selected sources", value: output.selectedSourceCount === null ? "N/A" : formatNumber(output.selectedSourceCount, 0) },
    { label: "Active plants", value: output.activePlantCount === null ? "N/A" : formatNumber(output.activePlantCount, 0) },
    { label: "Total demand", value: formatMlPerDay(output.totalDemandMlPerDay) },
    { label: "Total withdrawal", value: formatMlPerDay(output.totalWithdrawalMlPerDay) },
    { label: "Total treated", value: formatMlPerDay(output.totalTreatedMlPerDay) },
    { label: "Total delivered", value: formatMlPerDay(output.totalDeliveredMlPerDay) },
    { label: "Total cost", value: formatCurrency(output.totalCost) },
  ];

  return (
    <Card>
      <CardHeader title={`${label} Optimisation Summary`} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <StatusPill label={statusText} tone={statusTone} />
        {output.costReconciles === true ? (
          <StatusPill label="Cost reconciled" tone="success" />
        ) : output.costReconciles === false ? (
          <StatusPill label="Cost mismatch" tone="warning" />
        ) : null}
      </div>
      <div className="grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-3">
        {metrics.map((metric) => <SummaryMetricCard key={metric.label} {...metric} />)}
      </div>
      <dl className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-xs text-ink-muted">
        <div><dt className="inline">Feasible: </dt><dd className="inline font-medium text-ink">{output.solverIsFeasible === null ? "N/A" : output.solverIsFeasible ? "Yes" : "No"}</dd></div>
        <div><dt className="inline">Optimal: </dt><dd className="inline font-medium text-ink">{output.solverIsOptimal === null ? "N/A" : output.solverIsOptimal ? "Yes" : "No"}</dd></div>
        <div><dt className="inline">Solver objective: </dt><dd className="inline font-medium text-ink">{formatNumber(output.solverObjectiveValue)}</dd></div>
      </dl>
    </Card>
  );
}

interface MetricRow {
  label: string;
  baseline: number | null;
  comparison: number | null;
  format: (value: number | null) => string;
}

function DifferenceTable({ baseline, comparison }: RunComparisonResultsProps) {
  const a = baseline.milpOutput;
  const b = comparison.milpOutput;
  const rows: MetricRow[] = [
    { label: "Solver objective", baseline: a?.solverObjectiveValue ?? baseline.run.objectiveValue ?? null, comparison: b?.solverObjectiveValue ?? comparison.run.objectiveValue ?? null, format: formatCurrency },
    { label: "Total cost", baseline: a?.totalCost ?? null, comparison: b?.totalCost ?? null, format: formatCurrency },
    { label: "Total demand", baseline: a?.totalDemandMlPerDay ?? null, comparison: b?.totalDemandMlPerDay ?? null, format: formatMlPerDay },
    { label: "Total withdrawal", baseline: a?.totalWithdrawalMlPerDay ?? null, comparison: b?.totalWithdrawalMlPerDay ?? null, format: formatMlPerDay },
    { label: "Total treated", baseline: a?.totalTreatedMlPerDay ?? null, comparison: b?.totalTreatedMlPerDay ?? null, format: formatMlPerDay },
    { label: "Total delivered", baseline: a?.totalDeliveredMlPerDay ?? null, comparison: b?.totalDeliveredMlPerDay ?? null, format: formatMlPerDay },
    { label: "Selected sources", baseline: a?.selectedSourceCount ?? null, comparison: b?.selectedSourceCount ?? null, format: (v) => v === null ? "N/A" : formatNumber(v, 0) },
    { label: "Active plants", baseline: a?.activePlantCount ?? null, comparison: b?.activePlantCount ?? null, format: (v) => v === null ? "N/A" : formatNumber(v, 0) },
    { label: "Solve time", baseline: a?.solveTimeMs ?? baseline.run.solveTimeMs ?? null, comparison: b?.solveTimeMs ?? comparison.run.solveTimeMs ?? null, format: formatSolveTime },
  ];

  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full min-w-[780px] text-sm">
        <thead className="bg-surface-alt">
          <tr className="text-left">
            <th className="p-3 font-semibold">Metric</th><th className="p-3 font-semibold">Baseline</th><th className="p-3 font-semibold">Comparison</th><th className="p-3 font-semibold">Difference</th><th className="p-3 font-semibold">Change</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const valid = typeof row.baseline === "number" && typeof row.comparison === "number";
            const difference = valid ? row.comparison! - row.baseline! : null;
            const percentage = difference !== null && row.baseline !== 0 ? (difference / Math.abs(row.baseline!)) * 100 : null;
            return (
              <tr key={row.label} className="border-t border-border">
                <td className="p-3 font-medium text-ink">{row.label}</td>
                <td className="whitespace-nowrap p-3 tabular-nums text-ink-muted">{row.format(row.baseline)}</td>
                <td className="whitespace-nowrap p-3 tabular-nums text-ink">{row.format(row.comparison)}</td>
                <td className="whitespace-nowrap p-3 font-medium tabular-nums text-ink">
                  {difference === null ? "N/A" : `${difference < 0 ? "−" : difference > 0 ? "+" : ""}${row.format(Math.abs(difference))}`}
                </td>
                <td className="whitespace-nowrap p-3">
                  {percentage === null ? (
                    <span className="text-ink-faint">N/A</span>
                  ) : (
                    <span className={difference === 0 ? "text-ink-muted" : difference! < 0 ? "font-medium text-success" : "font-medium text-danger"}>
                      {percentage > 0 ? "+" : ""}{percentage.toFixed(2)}%
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ExplicitStatus({
  value,
  trueLabel,
  falseLabel,
}: {
  value: boolean | null;
  trueLabel: string;
  falseLabel: string;
}) {
  if (value === null) return <span className="text-xs text-ink-faint">Status not reported</span>;
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${value ? "text-success" : "text-danger"}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${value ? "bg-success" : "bg-danger"}`} />
      {value ? trueLabel : falseLabel}
    </span>
  );
}

function DeltaCell({
  baseline,
  comparison,
  format,
}: {
  baseline: number | null;
  comparison: number | null;
  format: (value: number | null) => string;
}) {
  if (baseline === null || comparison === null) return <span className="text-ink-faint">N/A</span>;
  const difference = comparison - baseline;
  return (
    <span className={difference === 0 ? "text-ink-muted" : difference < 0 ? "font-medium text-success" : "font-medium text-danger"}>
      {difference < 0 ? "−" : difference > 0 ? "+" : ""}
      {format(Math.abs(difference))}
    </span>
  );
}

interface DemandRow {
  key: string;
  zoneId: string;
  zoneName: string | null;
  demand: number | null;
  delivered: number | null;
  unmet: number | null;
  surplus: number | null;
  satisfied: boolean | null;
}

function normalizeDemand(output: MilpModelOutputDto | null, side: "baseline" | "comparison"): DemandRow[] {
  return asArray(output?.demandZones).map((raw, index) => {
    const row = asRecord(raw);
    const zoneId = pickString(row, "zone_id", "zoneId");
    return {
      key: zoneId ? zoneId.trim().toLowerCase() : `${side}:unidentified:${index}`,
      zoneId: zoneId ?? "Unidentified zone",
      zoneName: pickString(row, "zone_name", "zoneName"),
      demand: pickNumber(row, "demand_ml_per_day", "demandMlPerDay"),
      delivered: pickNumber(row, "delivered_ml_per_day", "deliveredMlPerDay"),
      unmet: pickNumber(row, "unmet_demand_ml_per_day", "unmetDemandMlPerDay"),
      surplus: pickNumber(row, "surplus_ml_per_day", "surplusMlPerDay"),
      satisfied: pickBoolean(row, "demand_satisfied", "demandSatisfied"),
    };
  });
}

function DemandSideMetrics({ row }: { row: DemandRow | undefined }) {
  if (!row) return <span className="text-sm text-ink-faint">Zone not present in this run</span>;
  const metrics = [
    ["Demand", row.demand],
    ["Delivered", row.delivered],
    ["Unmet", row.unmet],
    ["Surplus", row.surplus],
  ] as const;
  return (
    <div className="min-w-0">
      <div className="grid grid-cols-2 gap-x-4 gap-y-3">
        {metrics.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <p className="text-xs text-ink-faint">{label}</p>
            <p className="mt-1 break-words text-sm font-semibold tabular-nums text-ink">{formatMlPerDay(value)}</p>
          </div>
        ))}
      </div>
      <div className="mt-3 border-t border-border pt-3">
        <ExplicitStatus value={row.satisfied} trueLabel="Satisfied" falseLabel="Unmet" />
      </div>
    </div>
  );
}

function DemandComparison({ baseline, comparison }: RunComparisonResultsProps) {
  const left = normalizeDemand(baseline.milpOutput, "baseline");
  const right = normalizeDemand(comparison.milpOutput, "comparison");
  const leftMap = new Map(left.map((row) => [row.key, row]));
  const rightMap = new Map(right.map((row) => [row.key, row]));
  const keys = Array.from(new Set([...left.map((row) => row.key), ...right.map((row) => row.key)]));
  if (keys.length === 0) return <EmptyState title="No demand results available" description="Neither selected run has reported demand-zone results." />;

  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full min-w-[1000px] text-sm">
        <thead className="bg-surface-alt">
          <tr className="text-left">
            <th className="w-44 p-4 font-semibold">Demand zone</th>
            <th className="p-4 font-semibold">Baseline run</th>
            <th className="p-4 font-semibold">Comparison run</th>
            <th className="w-36 p-4 font-semibold">Delivered difference</th>
            <th className="w-36 p-4 font-semibold">Unmet difference</th>
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => {
            const a = leftMap.get(key);
            const b = rightMap.get(key);
            const display = a ?? b!;
            return (
              <tr key={key} className="border-t border-border align-top">
                <td className="p-4">
                  <p className="font-semibold text-ink">{display.zoneName ?? display.zoneId}</p>
                  <p className="mt-1 font-mono text-xs text-ink-faint">{display.zoneId}</p>
                </td>
                <td className="p-4"><DemandSideMetrics row={a} /></td>
                <td className="p-4"><DemandSideMetrics row={b} /></td>
                <td className="p-4 tabular-nums"><DeltaCell baseline={a?.delivered ?? null} comparison={b?.delivered ?? null} format={formatMlPerDay} /></td>
                <td className="p-4 tabular-nums"><DeltaCell baseline={a?.unmet ?? null} comparison={b?.unmet ?? null} format={formatMlPerDay} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

interface QualityRow {
  key: string;
  plantId: string;
  parameterId: string;
  unit: string | null;
  value: number | null;
  lowerLimit: number | null;
  upperLimit: number | null;
  withinLimits: boolean | null;
  isBinding: boolean | null;
}

function normalizeQuality(output: MilpModelOutputDto | null, side: "baseline" | "comparison"): QualityRow[] {
  if (!output) return [];
  const root = asRecord(output.quality);
  const plantEntries = asArray(pick(root, "plant_inflow", "plantInflow"));
  if (plantEntries.length > 0) {
    return plantEntries.flatMap((plantRaw, plantIndex) => {
      const plant = asRecord(plantRaw);
      const plantId = pickString(plant, "plant_id", "plantId") ?? `Unidentified plant ${plantIndex + 1}`;
      const parameters = asArray(pick(plant, "parameters"));
      return parameters.map((parameterRaw, parameterIndex) => {
        const parameter = asRecord(parameterRaw);
        const parameterId = pickString(parameter, "parameter_id", "parameterId") ?? `Unidentified parameter ${parameterIndex + 1}`;
        const directBinding = pickBoolean(parameter, "is_binding", "isBinding");
        const bindingLower = pickBoolean(parameter, "binding_lower", "bindingLower");
        const bindingUpper = pickBoolean(parameter, "binding_upper", "bindingUpper");
        const isBinding = directBinding ?? (bindingLower === null && bindingUpper === null ? null : bindingLower === true || bindingUpper === true);
        const stable = !plantId.startsWith("Unidentified plant ") && !parameterId.startsWith("Unidentified parameter ");
        return {
          key: stable ? `${plantId.trim().toLowerCase()}|${parameterId.trim().toLowerCase()}` : `${side}:quality:${plantIndex}:${parameterIndex}`,
          plantId,
          parameterId,
          unit: pickString(parameter, "reported_unit", "model_unit", "unit"),
          value: pickNumber(parameter, "reported_value", "blended_value", "model_value", "value"),
          lowerLimit: pickNumber(parameter, "lower_limit", "model_min", "lowerLimit"),
          upperLimit: pickNumber(parameter, "upper_limit", "model_max", "upperLimit"),
          withinLimits: pickBoolean(parameter, "within_limits", "withinLimits"),
          isBinding,
        };
      });
    });
  }

  const flatRows = Array.isArray(output.quality) ? output.quality : asArray(pick(root, "results", "rows"));
  return flatRows.map((raw, index) => {
    const row = asRecord(raw);
    const plantId = pickString(row, "plant_id", "plantId") ?? `Unidentified plant ${index + 1}`;
    const parameterId = pickString(row, "parameter_id", "parameterId") ?? `Unidentified parameter ${index + 1}`;
    const stable = !plantId.startsWith("Unidentified plant ") && !parameterId.startsWith("Unidentified parameter ");
    return {
      key: stable ? `${plantId.trim().toLowerCase()}|${parameterId.trim().toLowerCase()}` : `${side}:quality:${index}`,
      plantId,
      parameterId,
      unit: pickString(row, "unit"),
      value: pickNumber(row, "blended_value", "reported_value", "value"),
      lowerLimit: pickNumber(row, "lower_limit", "model_min"),
      upperLimit: pickNumber(row, "upper_limit", "model_max"),
      withinLimits: pickBoolean(row, "within_limits", "withinLimits"),
      isBinding: pickBoolean(row, "is_binding", "isBinding"),
    };
  });
}

function QualityStatus({ row }: { row: QualityRow | undefined }) {
  if (!row) return <span className="text-xs text-ink-faint">Parameter not present</span>;
  if (row.withinLimits !== null) return <ExplicitStatus value={row.withinLimits} trueLabel="Within limits" falseLabel="Limit violated" />;
  if (row.isBinding === true) return <span className="text-xs font-semibold text-warning">Binding</span>;
  if (row.isBinding === false) return <span className="text-xs text-ink-muted">Not binding</span>;
  return <span className="text-xs text-ink-faint">Status not reported</span>;
}

function QualityValue({ row }: { row: QualityRow | undefined }) {
  if (!row) return <span className="text-ink-faint">N/A</span>;
  return (
    <div className="min-w-0">
      <p className="break-words text-base font-semibold tabular-nums text-ink">
        {row.value === null ? "N/A" : row.unit ? formatUnit(row.value, row.unit) : formatNumber(row.value)}
      </p>
      <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-ink-muted">
        <div className="min-w-0"><p className="text-ink-faint">Lower limit</p><p className="break-words font-medium">{row.lowerLimit === null ? "N/A" : formatNumber(row.lowerLimit)}</p></div>
        <div className="min-w-0"><p className="text-ink-faint">Upper limit</p><p className="break-words font-medium">{row.upperLimit === null ? "N/A" : formatNumber(row.upperLimit)}</p></div>
      </div>
      <div className="mt-3"><QualityStatus row={row} /></div>
    </div>
  );
}

function QualityComparison({ baseline, comparison }: RunComparisonResultsProps) {
  const left = normalizeQuality(baseline.milpOutput, "baseline");
  const right = normalizeQuality(comparison.milpOutput, "comparison");
  const leftMap = new Map(left.map((row) => [row.key, row]));
  const rightMap = new Map(right.map((row) => [row.key, row]));
  const keys = Array.from(new Set([...left.map((row) => row.key), ...right.map((row) => row.key)]));
  if (keys.length === 0) return <EmptyState title="No water-quality results available" description="Neither selected run has reported water-quality results." />;

  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full min-w-[1050px] text-sm">
        <thead className="bg-surface-alt">
          <tr className="text-left">
            <th className="w-48 p-4 font-semibold">Plant / Parameter</th>
            <th className="p-4 font-semibold">Baseline run</th>
            <th className="p-4 font-semibold">Comparison run</th>
            <th className="w-40 p-4 font-semibold">Value difference</th>
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => {
            const a = leftMap.get(key);
            const b = rightMap.get(key);
            const display = a ?? b!;
            const sameUnit = a !== undefined && b !== undefined && a.unit === b.unit;
            const delta = sameUnit && a.value !== null && b.value !== null ? b.value - a.value : null;
            return (
              <tr key={key} className="border-t border-border align-top">
                <td className="p-4">
                  <p className="font-semibold text-ink">{display.plantId}</p>
                  <p className="mt-1 text-sm capitalize text-ink-muted">{display.parameterId}</p>
                </td>
                <td className="p-4"><QualityValue row={a} /></td>
                <td className="p-4"><QualityValue row={b} /></td>
                <td className="p-4 tabular-nums">
                  {delta === null ? (
                    <span className="text-ink-faint">{a && b && a.unit !== b.unit ? "Different units" : "N/A"}</span>
                  ) : (
                    <span className={delta === 0 ? "text-ink-muted" : "font-medium text-ink"}>
                      {delta < 0 ? "−" : delta > 0 ? "+" : ""}
                      {display.unit ? formatUnit(Math.abs(delta), display.unit) : formatNumber(Math.abs(delta))}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-border px-4 py-3 text-xs text-ink-faint">
        Water-quality results represent blend at plant inflow, not post-treatment water quality. Status is shown only when reported by the run output.
      </p>
    </div>
  );
}

export function RunComparisonResults({ baseline, comparison }: RunComparisonResultsProps) {
  const a = baseline.milpOutput;
  const b = comparison.milpOutput;
  return (
    <div className="mt-8 flex flex-col gap-7">
      <section>
        <h2 className="mb-4 text-lg font-semibold text-ink">Selected Runs</h2>
        <ComparisonPair
          baseline={<RunHeader label="Baseline Run" run={baseline} />}
          comparison={<RunHeader label="Comparison Run" run={comparison} />}
        />
      </section>

      <ComparisonOverview baseline={baseline} comparison={comparison} />

      <section>
        <h2 className="mb-4 text-lg font-semibold text-ink">Key Metric Differences</h2>
        <DifferenceTable baseline={baseline} comparison={comparison} />
      </section>

      <Collapsible summary="Scenario and Input Configuration" defaultOpen>
        <ComparisonPair
          baseline={<RunInputSnapshot input={baseline.input} scenario={baseline.scenario} />}
          comparison={<RunInputSnapshot input={comparison.input} scenario={comparison.scenario} />}
        />
      </Collapsible>

      <Collapsible summary="Solver Execution and Run Progress" defaultOpen>
        <ComparisonPair
          baseline={
            <RunWorkflowProgress
              status={baseline.run.status}
              progressMessage={baseline.run.progressMessage}
              milpStartedAt={baseline.run.milpStartedAt}
              milpCompletedAt={baseline.run.milpCompletedAt}
              runId={baseline.run.runId}
              scenarioId={baseline.run.scenarioId}
              scenarioName={baseline.run.scenarioName}
              objectiveValue={baseline.run.objectiveValue}
              solveTimeMs={baseline.run.solveTimeMs}
            />
          }
          comparison={
            <RunWorkflowProgress
              status={comparison.run.status}
              progressMessage={comparison.run.progressMessage}
              milpStartedAt={comparison.run.milpStartedAt}
              milpCompletedAt={comparison.run.milpCompletedAt}
              runId={comparison.run.runId}
              scenarioId={comparison.run.scenarioId}
              scenarioName={comparison.run.scenarioName}
              objectiveValue={comparison.run.objectiveValue}
              solveTimeMs={comparison.run.solveTimeMs}
            />
          }
        />
      </Collapsible>

      <section>
        <h2 className="mb-4 text-lg font-semibold text-ink">Optimisation Summary</h2>
        <ComparisonPair
          baseline={<OptimisationSummaryPanel label="Baseline" run={baseline} />}
          comparison={<OptimisationSummaryPanel label="Comparison" run={comparison} />}
        />
      </section>

      <Collapsible summary="Source Selection and Allocation">
        <ComparisonPair
          baseline={a ? <MilpSourceResults output={a} /> : <EmptyState title="Source results unavailable" />}
          comparison={b ? <MilpSourceResults output={b} /> : <EmptyState title="Source results unavailable" />}
        />
      </Collapsible>

      <Collapsible summary="Treatment Plant Utilisation">
        <ComparisonPair
          baseline={a ? <MilpPlantResults output={a} /> : <EmptyState title="Plant results unavailable" />}
          comparison={b ? <MilpPlantResults output={b} /> : <EmptyState title="Plant results unavailable" />}
        />
      </Collapsible>

      <Collapsible summary="Network Flow Results">
        <ComparisonPair
          baseline={a ? <MilpFlowResults output={a} /> : <EmptyState title="Flow results unavailable" />}
          comparison={b ? <MilpFlowResults output={b} /> : <EmptyState title="Flow results unavailable" />}
        />
      </Collapsible>

      <Collapsible summary="Demand Fulfilment" defaultOpen>
        <DemandComparison baseline={baseline} comparison={comparison} />
      </Collapsible>

      <Collapsible summary="Water Quality" defaultOpen>
        <QualityComparison baseline={baseline} comparison={comparison} />
      </Collapsible>

      <Collapsible summary="Detailed Cost Breakdown">
        <ComparisonPair
          baseline={a ? <MilpCostBreakdown output={a} /> : <EmptyState title="Cost breakdown unavailable" />}
          comparison={b ? <MilpCostBreakdown output={b} /> : <EmptyState title="Cost breakdown unavailable" />}
        />
      </Collapsible>

      <Collapsible summary="Binding Constraints and Warnings">
        <ComparisonPair
          baseline={a ? <MilpBindingConstraints output={a} /> : <EmptyState title="Constraint results unavailable" />}
          comparison={b ? <MilpBindingConstraints output={b} /> : <EmptyState title="Constraint results unavailable" />}
        />
      </Collapsible>
    </div>
  );
}
