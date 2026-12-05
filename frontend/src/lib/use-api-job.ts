"use client";

import { useEffect, useRef, useState } from "react";
import { submitAndPoll } from "@/lib/api-client";
import type { JobStatus } from "@/types";

export function useApiJob<T extends { status: JobStatus }>(path: string) {
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<T>();
  const [error, setError] = useState<string>();
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => {
    active.current?.abort();
    active.current = null;
  }, []);

  async function submit(init: RequestInit) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setPending(true);
    setResult(undefined);
    setError(undefined);
    try {
      setResult(await submitAndPoll<T>(path, init, controller.signal));
    } catch (error) {
      if (!controller.signal.aborted) {
        setError(error instanceof Error ? error.message : "The API could not complete the request.");
      }
    } finally {
      if (active.current === controller) {
        active.current = null;
        setPending(false);
      }
    }
  }
  return { submit, pending, result, error };
}
