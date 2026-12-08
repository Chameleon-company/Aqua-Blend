"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getRunAggregate } from "@/services/runApi";
import { getDiagnostics } from "@/services/analysisApi";
import { toAppError } from "@/services/errorMapping";
import { isTerminalWorkflowStatus } from "@/types/run";
import {
  mapAiOutputToAiAnalysisResult,
  mapMilpOutputToViewModel,
} from "@/utils/runResultAdapters";
import type { Run, RunAggregateDto } from "@/types/run";
import type { MilpResultViewModel } from "@/types/milp-results";
import type { AIAnalysisResult } from "@/types/ai-analysis";
import type { DiagnosticsResult } from "@/types/diagnostics";
import type { AppError } from "@/types/errors";

const POLL_INTERVAL_MS = 3000;

export type AsyncPhase = "idle" | "loading" | "ready" | "failed";

export interface UseRunPollingResult {
  run?: Run;
  loading: boolean;
  error?: AppError;
  resultsPhase: AsyncPhase;
  results?: MilpResultViewModel;
  resultsError?: AppError;
  aiPhase: AsyncPhase;
  aiAnalysis?: AIAnalysisResult;
  aiError?: AppError;
  diagnosticsPhase: AsyncPhase;
  diagnostics?: DiagnosticsResult;
  diagnosticsError?: AppError;
}

function aggregateToLegacyRun(aggregate: RunAggregateDto): Run {
  const dto = aggregate.run;

  return {
    runId: dto.runId,
    scenarioId: dto.scenarioId,
    scenarioName: dto.scenarioName ?? undefined,
    status: dto.status as Run["status"],
    solverOutcome: (dto.solverOutcome ?? undefined) as Run["solverOutcome"],
    progressMessage: dto.progressMessage ?? undefined,
    createdAt: dto.createdAt,
    solveTimeMs: dto.solveTimeMs ?? undefined,
    objectiveValue: dto.objectiveValue ?? undefined,
    error: dto.error ?? undefined,
  };
}

export function useRunPolling(runId: string): UseRunPollingResult {
  const [run, setRun] = useState<Run | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<AppError | undefined>(undefined);

  const [resultsPhase, setResultsPhase] = useState<AsyncPhase>("idle");
  const [results, setResults] = useState<MilpResultViewModel | undefined>(
    undefined,
  );
  const [resultsError, setResultsError] = useState<AppError | undefined>(
    undefined,
  );

  const [aiPhase, setAiPhase] = useState<AsyncPhase>("idle");
  const [aiAnalysis, setAiAnalysis] = useState<AIAnalysisResult | undefined>(
    undefined,
  );
  const [aiError] = useState<AppError | undefined>(undefined);

  const [diagnosticsPhase, setDiagnosticsPhase] =
    useState<AsyncPhase>("idle");
  const [diagnostics, setDiagnostics] = useState<
    DiagnosticsResult | undefined
  >(undefined);
  const [diagnosticsError, setDiagnosticsError] = useState<
    AppError | undefined
  >(undefined);

  const fetchedTerminalDataRef = useRef(false);

  const applyTerminalData = useCallback(
    (aggregate: RunAggregateDto) => {
      if (fetchedTerminalDataRef.current) return;

      fetchedTerminalDataRef.current = true;

      const { run: dto, milpOutput, aiOutput } = aggregate;

      if (dto.status === "failed") return;

      if (milpOutput) {
        setResults(mapMilpOutputToViewModel(dto, milpOutput));
        setResultsPhase("ready");
        setResultsError(undefined);
      } else {
        setResultsError(
          toAppError(
            new Error("No optimisation result is available for this run."),
          ),
        );
        setResultsPhase("failed");
      }

      setAiAnalysis(
        mapAiOutputToAiAnalysisResult(dto.runId, dto.status, aiOutput),
      );
      setAiPhase("ready");

      if (milpOutput?.solverIsFeasible === false) {
        setDiagnosticsPhase("loading");

        getDiagnostics(runId)
          .then((data) => {
            setDiagnostics(data);
            setDiagnosticsPhase("ready");
          })
          .catch((err) => {
            setDiagnosticsError(toAppError(err));
            setDiagnosticsPhase("failed");
          });
      }
    },
    [runId],
  );

  useEffect(() => {
    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | null = null;
    let inFlight = false;

    fetchedTerminalDataRef.current = false;
    // Reset the request state when the selected run changes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(undefined);

    function scheduleNextPoll() {
      if (cancelled) return;

      timeoutId = setTimeout(() => {
        void poll();
      }, POLL_INTERVAL_MS);
    }

    async function poll() {
      if (cancelled || inFlight) return;

      inFlight = true;

      try {
        const aggregate = await getRunAggregate(runId);

        if (cancelled) return;

        setRun(aggregateToLegacyRun(aggregate));
        setLoading(false);
        setError(undefined);

        if (isTerminalWorkflowStatus(aggregate.run.status)) {
          if (timeoutId) {
            clearTimeout(timeoutId);
            timeoutId = null;
          }

          applyTerminalData(aggregate);
          return;
        }

        scheduleNextPoll();
      } catch (err) {
        if (cancelled) return;

        setLoading(false);
        setError(toAppError(err));

        // A temporary request failure must not permanently stop polling.
        scheduleNextPoll();
      } finally {
        inFlight = false;
      }
    }

    void poll();

    return () => {
      cancelled = true;

      if (timeoutId) {
        clearTimeout(timeoutId);
        timeoutId = null;
      }
    };
  }, [runId, applyTerminalData]);

  return {
    run,
    loading,
    error,
    resultsPhase,
    results,
    resultsError,
    aiPhase,
    aiAnalysis,
    aiError,
    diagnosticsPhase,
    diagnostics,
    diagnosticsError,
  };
}
