import type { EvidenceItem } from "@/types";

function documentLink(url: string | null | undefined, page?: number | null) {
  if (!url) return undefined;
  try {
    const link = new URL(url);
    if (link.protocol !== "https:" && link.protocol !== "http:") return undefined;
    if (page) link.hash = `page=${page}`;
    return link.href;
  } catch {
    return undefined;
  }
}

export function EvidenceLinks({ items }: { items: EvidenceItem[] }) {
  if (!items.length) return <p className="text-sm text-muted">No filing evidence was returned.</p>;
  return (
    <ul aria-label="Filing evidence" className="space-y-3 text-sm">
      {items.map((item, index) => {
        const href = documentLink(item.source_url, item.page);
        return (
          <li key={`${item.document_id}-${index}`} className="rounded-md border border-border p-3">
            {href ? <a className="text-brand-700 underline" href={href} target="_blank" rel="noreferrer">{item.title}</a> : item.title}
            <p className="mt-1 text-muted">{[item.page ? `Page ${item.page}` : item.location, item.line_item, item.reporting_period].filter(Boolean).join(" · ")}</p>
            {item.snippet && <p className="mt-1 text-muted">{item.snippet}</p>}
          </li>
        );
      })}
    </ul>
  );
}
