"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getRunAggregate } from "@/services/runApi";
import { toAppError } from "@/services/errorMapping";
import { isTerminalWorkflowStatus } from "@/types/run";
import type { RunAggregateDto } from "@/types/run";
import type { AppError } from "@/types/errors";

const POLL_INTERVAL_MS = 5000;

export interface UseRunAggregateResult {
  data?: RunAggregateDto;
  loading: boolean;
  error?: AppError;
  refresh: () => void;
}

export function useRunAggregate(runId: string): UseRunAggregateResult {
  const [data, setData] = useState<RunAggregateDto | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<AppError | undefined>(undefined);

  const triggerRef = useRef<() => void>(() => {});

  useEffect(() => {
    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | null = null;
    let inFlight = false;

    function clearScheduledPoll() {
      if (timeoutId) {
        clearTimeout(timeoutId);
        timeoutId = null;
      }
    }

    function scheduleNextPoll() {
      if (cancelled) return;

      clearScheduledPoll();

      timeoutId = setTimeout(() => {
        timeoutId = null;
        void poll();
      }, POLL_INTERVAL_MS);
    }

    async function poll() {
      if (cancelled || inFlight) return;

      inFlight = true;

      try {
        const next = await getRunAggregate(runId);

        if (cancelled) return;

        setData(next);
        setLoading(false);
        setError(undefined);

        if (isTerminalWorkflowStatus(next.run.status)) {
          clearScheduledPoll();
          return;
        }

        scheduleNextPoll();
      } catch (err) {
        if (cancelled) return;

        setLoading(false);
        setError(toAppError(err));

        // Retry after the normal polling interval instead of stopping.
        scheduleNextPoll();
      } finally {
        inFlight = false;
      }
    }

    triggerRef.current = () => {
      clearScheduledPoll();
      void poll();
    };

    void poll();

    return () => {
      cancelled = true;
      clearScheduledPoll();
      triggerRef.current = () => {};
    };
  }, [runId]);

  const refresh = useCallback(() => {
    triggerRef.current();
  }, []);

  return { data, loading, error, refresh };
}
