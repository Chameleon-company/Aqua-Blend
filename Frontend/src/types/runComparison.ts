import type { RunAggregateDto, RunSummary } from "@/types/run";

export interface RunOption extends RunSummary {
  scenarioName: string;
}

export interface RunPair {
  baseline: RunAggregateDto;
  comparison: RunAggregateDto;
}

export interface NumericDifference {
  baseline: number | null;
  comparison: number | null;
  difference: number | null;
  percentageChange: number | null;
}

export interface InputCompatibility {
  sameScenario: boolean;
  inputHashMatches: boolean | null;
  canonicalInputHashMatches: boolean | null;
  scenarioDataHashMatches: boolean | null;
  solverConfigHashMatches: boolean | null;
}

export interface RunComparisonData {
  runs: RunPair;
  compatibility: InputCompatibility;
}
