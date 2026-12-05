import type { ApiEnvelope, ApiErrorEnvelope, JobStatus } from "@/types";

const PREFIX = "/api/v1/";

export function apiPath(path: string) {
  const parsed = new URL(path, "https://niveshaksh.invalid");
  if (
    !path.startsWith(PREFIX) ||
    parsed.origin !== "https://niveshaksh.invalid" ||
    !parsed.pathname.startsWith(PREFIX)
  ) throw new Error("The API returned an invalid link.");
  return parsed.pathname + parsed.search;
}

function retryDelay(response: Response) {
  const value = response.headers.get("Retry-After");
  if (value === null) return 2000;
  const seconds = Number(value);
  const delay = Number.isFinite(seconds) ? seconds * 1000 : Date.parse(value) - Date.now();
  return Number.isFinite(delay) ? Math.max(1000, delay) : 2000;
}

class ApiFailure extends Error {
  constructor(message: string, readonly status: number, readonly retryAfter: number) {
    super(message);
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(apiPath(path), {
    ...init,
    credentials: "include",
    cache: "no-store",
    redirect: "error",
  });
  const payload: ApiEnvelope<T> | ApiErrorEnvelope | null = await response.json().catch(() => null);
  if (!response.ok || !payload || !("data" in payload)) {
    const error = payload && "error" in payload ? payload.error : undefined;
    const details = error?.details?.map(({ field, issue }) => `${field}: ${issue}`).join(" ");
    throw new ApiFailure(
      [error?.message ?? `API request failed (HTTP ${response.status}).`, details].filter(Boolean).join(" "),
      response.status,
      retryDelay(response),
    );
  }
  return payload.data;
}

export function jsonBody(body: object): RequestInit {
  return { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

export async function submitAndPoll<T extends { status: JobStatus }>(
  path: string,
  init: RequestInit,
  signal: AbortSignal,
): Promise<T> {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), 120000);
  const requestSignal = AbortSignal.any([signal, timeout.signal]);
  try {
    const job = await apiRequest<{ poll_url: string }>(path, { ...init, method: "POST", signal: requestSignal });
    while (!requestSignal.aborted) {
      let interval = 1000;
      try {
        const result = await apiRequest<T>(job.poll_url, { signal: requestSignal });
        if (result.status === "succeeded") return result;
        if (result.status !== "queued" && result.status !== "running") {
          throw new Error("The analysis did not complete. Please submit it again.");
        }
      } catch (error) {
        if (!(error instanceof ApiFailure) || error.status !== 429) throw error;
        interval = error.retryAfter;
      }
      await new Promise<void>((resolve) => {
        if (requestSignal.aborted) return resolve();
        const finish = () => {
          clearTimeout(wait);
          requestSignal.removeEventListener("abort", finish);
          resolve();
        };
        const wait = setTimeout(finish, Math.min(interval, 120000));
        requestSignal.addEventListener("abort", finish, { once: true });
      });
    }
    throw new Error("The analysis timed out. Please submit it again.");
  } catch (error) {
    if (timeout.signal.aborted) throw new Error("The analysis timed out. Please submit it again.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
