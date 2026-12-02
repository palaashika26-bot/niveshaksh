"use client";

import { SearchX } from "lucide-react";
import { useMemo, useState } from "react";

import { Button, Card, EmptyState } from "@/components/ui";
import {
  instrumentIdentifier,
  type Instrument,
  type InstrumentType,
} from "@/lib/instruments";

import { InstrumentCard } from "./instrument-card";
import { InstrumentSearch } from "./instrument-search";
import { InstrumentTypeTabs } from "./instrument-type-tabs";

export type MarketsExplorerProps = {
  instruments: readonly Instrument[];
};

function matchesQuery(instrument: Instrument, query: string): boolean {
  if (!query) return true;

  const haystack = [
    instrument.name,
    instrumentIdentifier(instrument),
    instrument.category,
  ]
    .join(" ")
    .toLowerCase();

  return haystack.includes(query);
}

export function MarketsExplorer({ instruments }: MarketsExplorerProps) {
  const [type, setType] = useState<InstrumentType>("stock");
  const [query, setQuery] = useState("");

  const counts = useMemo(
    () => ({
      stock: instruments.filter((item) => item.kind === "stock").length,
      fund: instruments.filter((item) => item.kind === "fund").length,
    }),
    [instruments],
  );

  const normalizedQuery = query.trim().toLowerCase();

  const filtered = useMemo(
    () =>
      instruments.filter(
        (instrument) =>
          instrument.kind === type &&
          matchesQuery(instrument, normalizedQuery),
      ),
    [instruments, type, normalizedQuery],
  );

  const hasQuery = normalizedQuery.length > 0;
  const typeLabel = type === "stock" ? "stock" : "mutual fund";

  return (
    <section aria-labelledby="instruments-heading" className="space-y-4">
      <h2 id="instruments-heading" className="sr-only">
        Instruments
      </h2>

      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <InstrumentTypeTabs
          value={type}
          counts={counts}
          onChange={setType}
        />
        <InstrumentSearch value={query} onChange={setQuery} />
      </div>

      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-xs text-muted" role="status">
          {filtered.length} {typeLabel}
          {filtered.length === 1 ? "" : "s"} shown
          {hasQuery ? ` for “${query.trim()}”` : ""}
        </p>
        <p className="text-xs text-subtle">
          Only instruments in the research inventory are listed.
        </p>
      </div>

      {filtered.length > 0 ? (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((instrument) => (
            <li key={instrumentIdentifier(instrument)} className="min-w-0">
              <InstrumentCard instrument={instrument} />
            </li>
          ))}
        </ul>
      ) : (
        <Card>
          <EmptyState
            icon={SearchX}
            title={
              hasQuery
                ? "No instruments match your search"
                : "No instruments available yet"
            }
            description={
              hasQuery
                ? "Try a company name, NSE symbol or AMFI scheme code. Only instruments present in the research inventory are listed."
                : "Instrument discovery will be populated from the connected research dataset and API in a later integration task."
            }
            action={
              hasQuery ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setQuery("")}
                >
                  Clear search
                </Button>
              ) : null
            }
            className="px-6 py-14"
          />
        </Card>
      )}
    </section>
  );
}
