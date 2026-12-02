const numberFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 2,
});

const dateFormatter = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/**
 * Formats a numeric value for display. The API always returns numbers with
 * explicit units; this helper is presentation only and never calculates a
 * financial metric.
 */
export function formatNumber(
  value: number | null | undefined,
  options?: Intl.NumberFormatOptions,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  if (options) {
    return new Intl.NumberFormat("en-IN", options).format(value);
  }

  return numberFormatter.format(value);
}

/** Formats a ratio (0.0123) as a percentage string ("1.2%"). */
export function formatPercent(
  value: number | null | undefined,
  fractionDigits = 1,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  return `${(value * 100).toFixed(fractionDigits)}%`;
}

/** Formats a crore value as an INR amount, e.g. "₹1,234.5 crore". */
export function formatInrCrore(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  return `₹${numberFormatter.format(value)} crore`;
}

/** Formats a YYYY-MM-DD date without shifting the day across time zones. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";

  const date = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return "—";

  return dateFormatter.format(date);
}
