"use client";

import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api-client";

export function useApiRead<T>(path: string) {
  const [attempt, setAttempt] = useState(0);
  const [response, setResponse] = useState<{ path: string; attempt: number; data?: T; error?: string }>();
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<T>(path, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(90000)]) }).then(
      (data) => {
        if (!controller.signal.aborted) setResponse({ path, attempt, data });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) {
          setResponse({ path, attempt, error: error instanceof Error ? error.message : "The API request failed." });
        }
      },
    );
    return () => controller.abort();
  }, [path, attempt]);
  const current = response?.path === path && response.attempt === attempt ? response : undefined;
  return { data: current?.data, error: current?.error, loading: !current, retry: () => setAttempt((value) => value + 1) };
}
