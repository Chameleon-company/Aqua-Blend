import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useRunPolling } from "./useRunPolling";
import type { RunAggregateDto } from "@/types/run";

vi.mock("@/services/runApi", () => ({
  getRunAggregate: vi.fn(),
}));

import { getRunAggregate } from "@/services/runApi";

const mockedGetRunAggregate = vi.mocked(getRunAggregate);

function makeAggregate(status: string): RunAggregateDto {
  return {
    run: {
      runId: "RUN-1",
      scenarioId: "SCN-1",
      scenarioName: null,
      status,
      solverOutcome: null,
      progressMessage: null,
      createdAt: "2026-01-01T00:00:00Z",
      solveTimeMs: null,
      objectiveValue: null,
      error: null,
      forceRerun: false,
      milpCacheHit: false,
      aiCacheHit: false,
      milpInputId: null,
      milpOutputId: null,
      aiOutputId: null,
      reusedMilpFromRunId: null,
      reusedAiFromRunId: null,
      milpStartedAt: null,
      milpCompletedAt: null,
      aiStartedAt: null,
      aiCompletedAt: null,
    },
    scenario: null,
    input: null,
    milpOutput: null,
    aiOutput: null,
  };
}

describe("useRunPolling", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    mockedGetRunAggregate.mockReset();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("retries after a temporary aggregate request failure", async () => {
    mockedGetRunAggregate
      .mockRejectedValueOnce(new Error("Temporary request failure"))
      .mockResolvedValueOnce(makeAggregate("queued"));

    const { result, unmount } = renderHook(() => useRunPolling("RUN-1"));

    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });

    expect(result.current.error).toBeDefined();
    expect(result.current.loading).toBe(false);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });

    expect(mockedGetRunAggregate).toHaveBeenCalledTimes(2);
    expect(result.current.run?.status).toBe("queued");
    expect(result.current.error).toBeUndefined();

    unmount();
  });
});
