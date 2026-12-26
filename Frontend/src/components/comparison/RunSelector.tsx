"use client";

import type { RunOption } from "@/types/runComparison";

interface RunSelectorProps {
  label: string;
  runs: RunOption[];
  value: string;
  onChange: (runId: string) => void;
  disabledRunId?: string;
}

export function RunSelector({
  label,
  runs,
  value,
  onChange,
  disabledRunId,
}: RunSelectorProps) {
  return (
    <div className="flex flex-col gap-2">
      <label className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
        {label}
      </label>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-lg border border-border-strong bg-surface px-3 py-3 text-sm text-ink outline-none transition focus:border-primary"
      >
        <option value="">Select an optimisation run</option>
        {runs.map((run) => (
          <option
            key={run.runId}
            value={run.runId}
            disabled={run.runId === disabledRunId}
          >
            {run.scenarioName} — {run.runId} — {run.status}
          </option>
        ))}
      </select>
      <p className="text-xs text-ink-faint">
        Select a different run for each comparison.
      </p>
    </div>
  );
}
