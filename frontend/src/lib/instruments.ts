import type { Assumption, Limitation } from "@/types";

/**
 * Instrument inventory confirmed by docs/00_DATA_AUDIT.md and the local
 * research dataset. Only identifiers and descriptive metadata live here.
 * No price, NAV, return or risk value is copied into the frontend.
 */

export type InstrumentType = "stock" | "fund";

export type StockDefinition = {
  kind: "stock";
  symbol: string;
  name: string;
  category: string;
  availability: string;
  dataNote?: string;
};

export type FundDefinition = {
  kind: "fund";
  code: string;
  name: string;
  category: string;
  availability: string;
  dataNote?: string;
};

export type Instrument = StockDefinition | FundDefinition;

export const stocks = [
  {
    kind: "stock",
    symbol: "HDFCBANK.NS",
    name: "HDFC Bank",
    category: "NSE-listed equity",
    availability: "Price history available",
  },
  {
    kind: "stock",
    symbol: "ICICIBANK.NS",
    name: "ICICI Bank",
    category: "NSE-listed equity",
    availability: "Price history available",
    dataNote:
      "Suspected vendor volume error flagged in the research data.",
  },
  {
    kind: "stock",
    symbol: "INFY.NS",
    name: "Infosys",
    category: "NSE-listed equity",
    availability: "Price history available",
  },
  {
    kind: "stock",
    symbol: "RELIANCE.NS",
    name: "Reliance Industries",
    category: "NSE-listed equity",
    availability: "Price history available",
    dataNote:
      "One zero-volume bar is dropped from the research series.",
  },
  {
    kind: "stock",
    symbol: "TCS.NS",
    name: "Tata Consultancy Services",
    category: "NSE-listed equity",
    availability: "Price history available",
  },
] as const satisfies readonly StockDefinition[];

export const funds = [
  {
    kind: "fund",
    code: "118955",
    name: "HDFC Flexi Cap Fund",
    category: "Flexi cap fund · Direct plan · Growth",
    availability: "NAV history available",
    dataNote:
      "No total-return benchmark in the research dataset.",
  },
  {
    kind: "fund",
    code: "120716",
    name: "UTI Nifty 50 Index Fund",
    category: "Index fund · Direct plan · Growth",
    availability: "NAV history available",
    dataNote:
      "No total-return benchmark in the research dataset.",
  },
  {
    kind: "fund",
    code: "122639",
    name: "Parag Parikh Flexi Cap Fund",
    category: "Flexi cap fund · Direct plan · Growth",
    availability: "NAV history available",
    dataNote:
      "No total-return benchmark in the research dataset.",
  },
] as const satisfies readonly FundDefinition[];

export const instruments: readonly Instrument[] = [...stocks, ...funds];

export function findStock(symbol: string): StockDefinition | undefined {
  return stocks.find((stock) => stock.symbol === symbol);
}

export function findFund(code: string): FundDefinition | undefined {
  return funds.find((fund) => fund.code === code);
}

export function instrumentIdentifier(instrument: Instrument): string {
  return instrument.kind === "stock" ? instrument.symbol : instrument.code;
}

export function instrumentHref(instrument: Instrument): string {
  return instrument.kind === "stock"
    ? `/stocks/${instrument.symbol}`
    : `/funds/${instrument.code}`;
}

export type MetricDefinition = {
  id: string;
  label: string;
  unit: string;
  description: string;
};

/**
 * Field names follow GET /api/v1/market/{symbol}/metrics and
 * docs/04_ENGINE_DESIGN.md §4.3.
 */
export const stockMetrics: readonly MetricDefinition[] = [
  {
    id: "total_return",
    label: "Total return",
    unit: "Ratio",
    description:
      "Dividend-adjusted simple total return across the study window, with dividends reinvested at the ex-date close.",
  },
  {
    id: "ann_volatility",
    label: "Annualised volatility",
    unit: "Ratio",
    description:
      "Standard deviation of daily log total returns, annualised over 252 trading days.",
  },
  {
    id: "sharpe",
    label: "Sharpe ratio",
    unit: "Ratio",
    description:
      "Annualised excess return per unit of volatility, using a flat 6.0% risk-free assumption.",
  },
  {
    id: "beta",
    label: "Beta",
    unit: "Ratio",
    description:
      "Sensitivity of stock total returns to the NIFTY 50 price index, estimated as an OLS slope.",
  },
  {
    id: "max_drawdown",
    label: "Maximum drawdown",
    unit: "Ratio",
    description:
      "Largest peak-to-trough decline in the total-return index, reported with its peak and trough dates.",
  },
  {
    id: "var_95_1d_historical",
    label: "Historical VaR (95%, 1-day)",
    unit: "Ratio",
    description:
      "One-day loss threshold from the historical return distribution, with losses reported as positive values.",
  },
];

/**
 * Field names follow GET /api/v1/funds/{fund_id}/metrics. Beta and
 * correlation are explicitly documented for funds, so they are allowed here.
 */
export const fundMetrics: readonly MetricDefinition[] = [
  {
    id: "fund_return",
    label: "Fund return",
    unit: "Ratio",
    description:
      "NAV end divided by NAV start minus one, across the common date window.",
  },
  {
    id: "benchmark_return",
    label: "NIFTY 50 price return",
    unit: "Ratio",
    description:
      "Benchmark return over the same common dates. The dataset contains the price index only.",
  },
  {
    id: "excess_vs_price_index",
    label: "Excess vs price index",
    unit: "Ratio",
    description:
      "Fund return minus the NIFTY 50 price-index return over the common window.",
  },
  {
    id: "tracking_error_ann",
    label: "Tracking error",
    unit: "Ratio",
    description:
      "Annualised standard deviation of the daily fund-minus-index return difference.",
  },
  {
    id: "beta",
    label: "Beta vs NIFTY 50",
    unit: "Ratio",
    description:
      "Sensitivity of fund returns to the NIFTY 50 price index. Portfolio holdings were not collected, so this is a statistical sensitivity, not a holdings-based exposure.",
  },
  {
    id: "correlation",
    label: "Correlation",
    unit: "Ratio",
    description:
      "Linear correlation of daily fund and NIFTY 50 price-index returns.",
  },
  {
    id: "fund_volatility_ann",
    label: "Fund volatility",
    unit: "Ratio",
    description:
      "Annualised standard deviation of daily fund returns over the common window.",
  },
];

export const stockAssumptions: readonly Assumption[] = [
  {
    id: "A1",
    text: "Risk-free rate is 6.0% per year, flat, divided by 252 per trading day.",
  },
  { id: "A2", text: "252 trading days per year." },
  {
    id: "A3",
    text: "Dividends are reinvested at the ex-date close.",
  },
  {
    id: "A4",
    text: "Benchmark is the NIFTY 50 price index (^NSEI); no total-return index is available.",
  },
];

export const fundAssumptions: readonly Assumption[] = [
  { id: "A2", text: "252 trading days per year." },
  {
    id: "A4",
    text: "Benchmark is the NIFTY 50 price index (^NSEI); no total-return index is available.",
  },
  {
    id: "A6",
    text: "The NIFTY trading calendar is used; comparisons are limited to dates common to the fund and benchmark series.",
  },
];

export const stockLimitations: readonly Limitation[] = [
  {
    id: "L1",
    text: "One year of data in a single market regime. The Sharpe standard error is approximately 1.0, so it is not statistically distinguishable from zero.",
  },
  {
    id: "L3",
    text: "Only Q1/Q2 FY27 result dates were collected. An “unexplained” anomaly means no matching event was collected, not that no cause exists.",
  },
  {
    id: "L4",
    text: "The benchmark is the NIFTY 50 price index and contains the stock itself, so it is not a clean market factor.",
  },
  {
    id: "L5",
    text: "Prices are unadjusted closes and dividend amounts come from a secondary source; total return depends on that assumption.",
  },
  {
    id: "L6",
    text: "No official NSE/BSE bhavcopy was collected, so vendor prices and volumes are unverified.",
  },
];

export const fundLimitations: readonly Limitation[] = [
  {
    id: "L1",
    text: "One year of data in a single market regime; annualised statistics are sensitive to this short window.",
  },
  {
    id: "L4",
    text: "The benchmark is the NIFTY 50 price index. Tracking difference against a total-return index cannot be computed.",
  },
  {
    id: "L12",
    text: "Portfolio holdings were not collected; beta and correlation describe return history, not portfolio composition.",
  },
];

export type AnomalyTest = {
  id: string;
  label: string;
  rule: string;
};

/** Deterministic screening rules from docs/04_ENGINE_DESIGN.md §4.4. */
export const anomalyTests: readonly AnomalyTest[] = [
  {
    id: "return_3sigma",
    label: "Return outlier",
    rule: "Daily total-return z-score beyond ±3σ of the full sample.",
  },
  {
    id: "volume_spike_3sigma_60d",
    label: "Volume spike",
    rule: "Volume beyond 3σ of the prior 60 trading days, current day excluded.",
  },
  {
    id: "range_outlier_3sigma",
    label: "Range outlier",
    rule: "High–low range beyond 3σ of the full-sample range distribution.",
  },
];
