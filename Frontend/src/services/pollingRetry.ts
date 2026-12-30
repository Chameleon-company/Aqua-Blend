import { ServiceError } from "@/services/errorMapping";

/**
 * Only transient failures should be retried by polling hooks.
 *
 * Network failures are TypeErrors in Fetch, but their messages differ
 * between browsers:
 * - Chrome: Failed to fetch
 * - Firefox: NetworkError when attempting to fetch resource
 * - Safari: Load failed
 *
 * HTTP 4xx responses are not retried. HTTP 5xx responses are retried.
 */
export function isRetryablePollingError(error: unknown): boolean {
  if (error instanceof ServiceError) {
    return (
      error.status !== undefined &&
      error.status >= 500 &&
      error.status <= 599
    );
  }

  if (error instanceof TypeError) {
    return /fetch|network|load failed/i.test(error.message);
  }

  if (error instanceof Error) {
    return (
      error.name === "TimeoutError" ||
      error.name === "AbortError"
    );
  }

  return false;
}

/**
 * Progressive retry delays.
 *
 * useRunPolling (3-second normal interval):
 * 3s -> 5s -> 10s -> 20s -> 40s -> 60s -> 60s...
 *
 * useRunAggregate (5-second normal interval):
 * 5s -> 10s -> 20s -> 40s -> 60s -> 60s...
 *
 * Retry attempts are not limited. The delay is capped at 60 seconds.
 */
const RETRY_DELAYS_MS = [
  3_000,
  5_000,
  10_000,
  20_000,
  40_000,
  60_000,
] as const;

export function getPollingRetryDelay(
  retryAttempt: number,
  normalIntervalMs: number,
): number {
  const delays = RETRY_DELAYS_MS.filter(
    (delay) => delay >= normalIntervalMs,
  );

  if (delays.length === 0) {
    return normalIntervalMs;
  }

  // retryAttempt is 1-based.
  const index = Math.min(
    Math.max(retryAttempt - 1, 0),
    delays.length - 1,
  );

  return delays[index] ?? normalIntervalMs;
}
