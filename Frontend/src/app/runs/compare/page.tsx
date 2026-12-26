"use client";

import { useEffect, useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { PageHeading } from "@/components/layout/PageHeading";
import { Button } from "@/components/ui/Button";
import { RunSelector } from "@/components/comparison/RunSelector";
import { RunComparisonResults } from "@/components/comparison/RunComparisonResults";
import { FailedState } from "@/components/states/FailedState";
import { TableSkeleton } from "@/components/states/Skeleton";
import { getAllRunOptions, getComparisonRun } from "@/services/runComparison";
import { isTerminalWorkflowStatus } from "@/types/run";
import type { RunAggregateDto } from "@/types/run";
import type { RunOption } from "@/types/runComparison";

interface ComparisonSelection {
  baselineId: string;
  comparisonId: string;
}

export default function RunComparisonPage() {
  const [runs, setRuns] = useState<RunOption[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [loadingComparison, setLoadingComparison] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selection, setSelection] = useState<ComparisonSelection>({
    baselineId: "",
    comparisonId: "",
  });
  const [baseline, setBaseline] = useState<RunAggregateDto | null>(null);
  const [comparison, setComparison] = useState<RunAggregateDto | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function loadRuns() {
      try {
        const result = await getAllRunOptions();
        if (!cancelled) {
          setRuns(result.runs);
          if (result.failedScenarioCount > 0) {
            setError(
              `Run history could not be loaded for ${result.failedScenarioCount} scenario(s). Some runs may be missing.`,
            );
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load available runs.");
        }
      } finally {
        if (!cancelled) setLoadingRuns(false);
      }
    }

    void loadRuns();
    return () => {
      cancelled = true;
    };
  }, []);

  const canCompare =
    selection.baselineId !== "" &&
    selection.comparisonId !== "" &&
    selection.baselineId !== selection.comparisonId &&
    runs
      .filter((run) =>
        [selection.baselineId, selection.comparisonId].includes(run.runId),
      )
      .every((run) => isTerminalWorkflowStatus(run.status));

  async function handleCompare() {
    if (!canCompare) return;

    setLoadingComparison(true);
    setError(null);
    setBaseline(null);
    setComparison(null);

    try {
      const [baselineResult, comparisonResult] = await Promise.all([
        getComparisonRun(selection.baselineId),
        getComparisonRun(selection.comparisonId),
      ]);
      setBaseline(baselineResult);
      setComparison(comparisonResult);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not compare the selected runs.",
      );
    } finally {
      setLoadingComparison(false);
    }
  }

  return (
    <PageContainer className="py-8">
      <PageHeading
        title="Run Comparison"
        description="Compare optimisation runs, identify differences and understand how changes affect the results."
      />

      {error ? (
        <div className="mb-5">
          <FailedState
            message="Comparison data could not be loaded completely."
            detail={error}
          />
        </div>
      ) : null}

      {loadingRuns ? (
        <TableSkeleton rows={3} columns={3} />
      ) : (
        <div className="flex flex-col gap-6">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-border bg-surface p-5">
              <RunSelector
                label="Baseline Run"
                runs={runs}
                value={selection.baselineId}
                onChange={(baselineId) => {
                  setSelection((current) => ({ ...current, baselineId }));
                  setBaseline(null);
                  setComparison(null);
                }}
                disabledRunId={selection.comparisonId}
              />
            </div>
            <div className="rounded-xl border border-border bg-surface p-5">
              <RunSelector
                label="Comparison Run"
                runs={runs}
                value={selection.comparisonId}
                onChange={(comparisonId) => {
                  setSelection((current) => ({ ...current, comparisonId }));
                  setBaseline(null);
                  setComparison(null);
                }}
                disabledRunId={selection.baselineId}
              />
            </div>
          </div>

          <div>
            <Button disabled={!canCompare || loadingComparison} onClick={handleCompare}>
              {loadingComparison ? "Comparing..." : "Compare Runs"}
            </Button>
          </div>

          {loadingComparison ? <TableSkeleton rows={4} columns={3} /> : null}

          {baseline && comparison ? (
            <RunComparisonResults
              baseline={baseline}
              comparison={comparison}
            />
          ) : null}
        </div>
      )}
    </PageContainer>
  );
}
