import { getScenarios } from "@/services/scenarioApi";
import { getScenarioRuns, getRunAggregate } from "@/services/runApi";
import type { RunAggregateDto } from "@/types/run";
import type { RunOption } from "@/types/runComparison";

export async function getAllRunOptions(): Promise<{
  runs: RunOption[];
  failedScenarioCount: number;
}> {
  const scenarios = await getScenarios();

  const results = await Promise.allSettled(
    scenarios.map(async (scenario) => {
      const runs = await getScenarioRuns(scenario.scenarioId);
      return runs.map((run) => ({
        ...run,
        scenarioName: scenario.scenarioName,
      }));
    }),
  );

  const successfulResults = results.flatMap((result) =>
    result.status === "fulfilled" ? result.value : [],
  );

  const failedScenarioCount = results.filter(
    (result) => result.status === "rejected",
  ).length;

  const runs = successfulResults.sort(
    (a, b) =>
      new Date(b.createdAt).getTime() -
      new Date(a.createdAt).getTime(),
  );

  if (scenarios.length > 0 && runs.length === 0) {
    throw new Error("Could not load run history for any scenario.");
  }

  return { runs, failedScenarioCount };
}

export function getComparisonRun(runId: string): Promise<RunAggregateDto> {
  return getRunAggregate(runId);
}
