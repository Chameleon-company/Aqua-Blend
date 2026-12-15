import { ServiceError } from "@/services/errorMapping";

/** Only transient failures should be retried by polling hooks. */
export function isRetryablePollingError(error: unknown): boolean {
  if (error instanceof ServiceError) {
    return error.status !== undefined && error.status >= 500 && error.status <= 599;
  }

  if (error instanceof TypeError) {
    return /fetch|network|failed to fetch/i.test(error.message);
  }

  if (error instanceof Error) {
    return error.name === "TimeoutError" || error.name === "AbortError";
  }

  return false;
}
