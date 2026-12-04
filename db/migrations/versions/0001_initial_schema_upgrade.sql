CREATE EXTENSION IF NOT EXISTS citext;

CREATE TYPE instrument_type AS ENUM ('stock', 'index');
CREATE TYPE adjustment_status AS ENUM ('raw', 'split_adjusted', 'total_return');
CREATE TYPE action_type AS ENUM ('cash_dividend', 'split', 'bonus');
CREATE TYPE doc_type AS ENUM (
    'financial_results', 'press_release', 'investor_presentation',
    'earnings_transcript', 'annual_report', 'media_release', 'other'
);
CREATE TYPE extraction_status AS ENUM ('pending', 'extracted', 'ocr_required', 'failed');
CREATE TYPE metric_code AS ENUM (
    'revenue', 'net_income', 'eps_basic', 'eps_diluted', 'total_income',
    'pat_owners', 'pat_incl_nci', 'ebitda'
);
CREATE TYPE unit_code AS ENUM (
    'INR_crore', 'INR_per_share', 'INR_lakh', 'INR_million',
    'percent', 'ratio', 'index_points', 'shares'
);
CREATE TYPE basis_code AS ENUM ('consolidated', 'standalone');
CREATE TYPE statement_type AS ENUM ('as_filed', 'vendor_standardised');
CREATE TYPE verification_status AS ENUM (
    'verified', 'differs', 'different_basis', 'not_verifiable', 'unverified'
);
CREATE TYPE claim_category AS ENUM (
    'financial_figure', 'return_promise', 'fund_performance', 'registration_claim',
    'risk_omission', 'other'
);
CREATE TYPE verdict AS ENUM ('supported', 'contradicted', 'inconclusive');
CREATE TYPE engine_code AS ENUM ('E1', 'E2', 'E3', 'E4');
CREATE TYPE job_status AS ENUM ('queued', 'running', 'succeeded', 'failed');
CREATE TYPE anomaly_test AS ENUM ('return_3sigma', 'volume_spike_3sigma_60d', 'range_outlier_3sigma');
CREATE TYPE anomaly_class AS ENUM ('explained_by_disclosure', 'explained_by_corporate_action', 'unexplained', 'n_a');
CREATE TYPE source_tier AS ENUM ('T1', 'T2', 'T3', 'T4', 'T5');
CREATE TYPE text_source AS ENUM ('user_text', 'pymupdf', 'ocr', 'manual');

CREATE TABLE data_sources (
    id smallserial PRIMARY KEY,
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    source_type text NOT NULL,
    tier source_tier NOT NULL,
    base_url text,
    local_reference text,
    retrieved_at timestamptz,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email citext NOT NULL UNIQUE,
    display_name text,
    role text NOT NULL DEFAULT 'investor',
    created_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz
);

CREATE TABLE instruments (
    symbol text PRIMARY KEY,
    name text NOT NULL,
    instrument_type instrument_type NOT NULL,
    exchange text NOT NULL,
    currency char(3) NOT NULL DEFAULT 'INR',
    benchmark_symbol text REFERENCES instruments (symbol),
    is_active boolean NOT NULL DEFAULT true,
    data_source_id smallint REFERENCES data_sources (id),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_instruments_type ON instruments (instrument_type);

CREATE TABLE market_prices (
    id bigserial PRIMARY KEY,
    symbol text NOT NULL REFERENCES instruments (symbol) ON DELETE RESTRICT,
    trade_date date NOT NULL,
    open numeric(14,4) NOT NULL CHECK (open > 0),
    high numeric(14,4) NOT NULL,
    low numeric(14,4) NOT NULL CHECK (low > 0),
    close numeric(14,4) NOT NULL CHECK (close > 0),
    volume bigint NOT NULL CHECK (volume >= 0),
    adjustment_status adjustment_status NOT NULL DEFAULT 'raw',
    data_source_id smallint NOT NULL REFERENCES data_sources (id),
    source_file text NOT NULL,
    source_row integer NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (symbol, trade_date, adjustment_status),
    CHECK (high >= GREATEST(open, close, low)),
    CHECK (low <= LEAST(open, close, high))
);
CREATE INDEX idx_prices_symbol_date ON market_prices (symbol, trade_date DESC);
CREATE INDEX idx_prices_date ON market_prices (trade_date);

CREATE TABLE corporate_actions (
    id bigserial PRIMARY KEY,
    symbol text NOT NULL REFERENCES instruments (symbol),
    action_type action_type NOT NULL,
    amount_per_share numeric(12,4) NOT NULL CHECK (amount_per_share >= 0),
    ex_date date NOT NULL,
    record_date date,
    data_source_id smallint NOT NULL REFERENCES data_sources (id),
    source_file text NOT NULL,
    verified boolean NOT NULL DEFAULT false,
    verified_note text,
    UNIQUE (symbol, action_type, ex_date)
);

CREATE TABLE fund_schemes (
    fund_id text PRIMARY KEY,
    name text NOT NULL,
    amc text,
    category text NOT NULL,
    plan text NOT NULL,
    option text NOT NULL,
    benchmark_symbol text REFERENCES instruments (symbol),
    benchmark_note text NOT NULL,
    data_source_id smallint REFERENCES data_sources (id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE fund_nav (
    id bigserial PRIMARY KEY,
    fund_id text NOT NULL REFERENCES fund_schemes (fund_id),
    nav_date date NOT NULL,
    nav numeric(14,4) NOT NULL CHECK (nav > 0),
    data_source_id smallint NOT NULL REFERENCES data_sources (id),
    source_file text NOT NULL,
    source_row integer NOT NULL,
    UNIQUE (fund_id, nav_date)
);
CREATE INDEX idx_nav_fund_date ON fund_nav (fund_id, nav_date DESC);

CREATE TABLE company_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol text REFERENCES instruments (symbol),
    company_name text NOT NULL,
    doc_type doc_type NOT NULL,
    title text NOT NULL,
    reporting_period text,
    period_end date,
    publication_date date NOT NULL,
    data_source_id smallint NOT NULL REFERENCES data_sources (id),
    source_url text NOT NULL,
    local_path text,
    sha256 char(64) NOT NULL UNIQUE,
    size_bytes bigint NOT NULL,
    mime_type text NOT NULL,
    page_count smallint,
    extraction_status extraction_status NOT NULL DEFAULT 'pending',
    text_sha256 char(64),
    extraction_notes text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_docs_symbol_period ON company_documents (symbol, period_end);
CREATE INDEX idx_docs_publication ON company_documents (publication_date);

CREATE TABLE document_pages (
    id bigserial PRIMARY KEY,
    document_id uuid NOT NULL REFERENCES company_documents (id) ON DELETE CASCADE,
    page_number smallint NOT NULL CHECK (page_number > 0),
    text text NOT NULL,
    char_count integer NOT NULL,
    extraction_method text_source NOT NULL,
    UNIQUE (document_id, page_number)
);
CREATE INDEX idx_document_pages_search ON document_pages USING gin (to_tsvector('english', text));

CREATE TABLE financial_metrics (
    id bigserial PRIMARY KEY,
    symbol text NOT NULL REFERENCES instruments (symbol),
    metric_code metric_code NOT NULL,
    value numeric(20,4),
    unit unit_code NOT NULL,
    period_label text NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    basis basis_code NOT NULL DEFAULT 'consolidated',
    statement_type statement_type NOT NULL,
    variant text NOT NULL DEFAULT 'primary',
    document_id uuid REFERENCES company_documents (id),
    page smallint,
    line_item text,
    data_source_id smallint NOT NULL REFERENCES data_sources (id),
    source_file text,
    source_row integer,
    source_column text,
    verification_status verification_status NOT NULL,
    tolerance_abs numeric(12,4),
    superseded_by bigint REFERENCES financial_metrics (id),
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (symbol, metric_code, period_end, basis, statement_type, variant)
);
CREATE INDEX idx_metrics_lookup ON financial_metrics (symbol, metric_code, period_end, basis);
CREATE INDEX idx_metrics_metric ON financial_metrics (metric_code, period_end);

CREATE TABLE uploaded_content (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('text', 'screenshot', 'pdf')),
    original_filename text,
    mime_type text NOT NULL,
    size_bytes integer NOT NULL CHECK (size_bytes BETWEEN 1 AND 10485760),
    sha256 char(64) NOT NULL,
    content bytea,
    extracted_text text,
    text_source text_source,
    page_count smallint,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL DEFAULT now() + interval '30 days'
);
CREATE INDEX idx_upload_session ON uploaded_content (session_id, created_at DESC);
CREATE INDEX idx_upload_sha ON uploaded_content (sha256);

CREATE TABLE analysis_results (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    engine engine_code NOT NULL,
    analysis_type text NOT NULL,
    status job_status NOT NULL DEFAULT 'queued',
    session_id uuid NOT NULL,
    input_hash char(71) NOT NULL,
    input_refs jsonb NOT NULL,
    output jsonb,
    methodology_version text NOT NULL,
    assumptions jsonb NOT NULL DEFAULT '[]',
    limitations jsonb NOT NULL DEFAULT '[]',
    error_code text,
    user_message text,
    internal_detail text,
    started_at timestamptz,
    completed_at timestamptz,
    duration_ms integer,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_analysis_session ON analysis_results (session_id, created_at DESC);
CREATE INDEX idx_analysis_status ON analysis_results (status, created_at);
CREATE INDEX idx_analysis_hash ON analysis_results (input_hash);

CREATE TABLE financial_claims (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id uuid NOT NULL REFERENCES analysis_results (id) ON DELETE CASCADE,
    upload_id uuid REFERENCES uploaded_content (id),
    source_text text NOT NULL,
    claim_text text NOT NULL,
    span_start integer,
    span_end integer,
    claim_category claim_category NOT NULL,
    claimed_metric text,
    claimed_value numeric(20,4),
    claimed_unit unit_code,
    claimed_period_label text,
    period_start date,
    period_end date,
    symbol text REFERENCES instruments (symbol),
    company_text text,
    extraction_method text NOT NULL,
    extraction_confidence numeric(3,2) CHECK (extraction_confidence BETWEEN 0 AND 1),
    verification_status text NOT NULL,
    verification_detail jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_claims_analysis ON financial_claims (analysis_id);
CREATE INDEX idx_claims_symbol ON financial_claims (symbol, claimed_metric);

CREATE TABLE anomalies (
    id bigserial PRIMARY KEY,
    symbol text NOT NULL REFERENCES instruments (symbol),
    trade_date date NOT NULL,
    test anomaly_test NOT NULL,
    value numeric(14,6) NOT NULL,
    z_score numeric(10,4) NOT NULL,
    classification anomaly_class NOT NULL,
    explanation text,
    disclosure_ref text,
    ex_date_ref text,
    nifty_z_same_day numeric(10,4),
    other_symbols_same_day text,
    method text NOT NULL,
    data_quality_note text,
    source_file text NOT NULL,
    source_row integer NOT NULL,
    methodology_version text NOT NULL,
    UNIQUE (symbol, trade_date, test)
);
CREATE INDEX idx_anomaly_date ON anomalies (trade_date DESC);
CREATE INDEX idx_anomaly_class ON anomalies (classification);
CREATE INDEX idx_anomaly_symbol ON anomalies (symbol, trade_date DESC);

CREATE TABLE reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    title text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 120),
    status job_status NOT NULL DEFAULT 'queued',
    analysis_refs jsonb NOT NULL,
    sections jsonb,
    sources jsonb NOT NULL DEFAULT '[]',
    limitations jsonb NOT NULL DEFAULT '[]',
    disclaimers jsonb NOT NULL,
    numeric_guard jsonb,
    methodology_version text NOT NULL,
    error_code text,
    user_message text,
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '90 days',
    CONSTRAINT reports_numeric_guard CHECK (
        status <> 'succeeded' OR (numeric_guard ->> 'violations') IS NOT DISTINCT FROM '0'
    )
);

CREATE TABLE claim_corpus_items (
    id uuid PRIMARY KEY,
    source_url text NOT NULL UNIQUE,
    platform text NOT NULL,
    published_at date NOT NULL,
    author_display_name text,
    raw_text text NOT NULL,
    screenshot_sha256 char(64),
    local_snapshot_path text,
    is_demo boolean NOT NULL DEFAULT true,
    collected_by text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE VIEW v_latest_metric AS
SELECT DISTINCT ON (symbol, metric_code, period_end, basis, statement_type, variant) *
FROM financial_metrics
WHERE superseded_by IS NULL
ORDER BY symbol, metric_code, period_end, basis, statement_type, variant, created_at DESC;

CREATE VIEW v_metric_pairs AS
SELECT
    filed.symbol, filed.metric_code, filed.period_end, filed.basis, filed.unit,
    filed.id AS filed_metric_id, filed.variant AS filed_variant, filed.value AS filed_value,
    vendor.id AS vendor_metric_id, vendor.variant AS vendor_variant, vendor.value AS vendor_value,
    vendor.value - filed.value AS difference,
    (vendor.value - filed.value) / NULLIF(filed.value, 0) AS difference_pct
FROM v_latest_metric AS filed
JOIN v_latest_metric AS vendor USING (symbol, metric_code, period_end, basis)
WHERE filed.statement_type = 'as_filed'
  AND filed.variant IN ('primary', 'derived')
  AND vendor.statement_type = 'vendor_standardised'
  AND vendor.unit = filed.unit;

CREATE VIEW v_anomaly_summary AS
SELECT symbol, test, classification, COUNT(*) AS count
FROM anomalies
GROUP BY symbol, test, classification;

CREATE VIEW v_coverage AS
SELECT
    instruments.symbol,
    prices.min_date,
    prices.max_date,
    COALESCE(prices.bar_count, 0) AS bar_count,
    COALESCE(dividends.dividend_count, 0) AS dividend_count
FROM instruments
LEFT JOIN (
    SELECT symbol, MIN(trade_date) AS min_date, MAX(trade_date) AS max_date, COUNT(*) AS bar_count
    FROM market_prices
    WHERE adjustment_status = 'raw'
    GROUP BY symbol
) AS prices USING (symbol)
LEFT JOIN (
    SELECT symbol, COUNT(*) AS dividend_count
    FROM corporate_actions
    WHERE action_type = 'cash_dividend'
    GROUP BY symbol
) AS dividends USING (symbol);

INSERT INTO data_sources (code, name, source_type, tier) VALUES
    ('company_filing', 'Company filings', 'primary_filing', 'T1'),
    ('amfi_snapshot', 'AMFI snapshot', 'official_body', 'T2'),
    ('yahoo_ohlcv', 'Yahoo Finance OHLCV', 'vendor', 'T3'),
    ('mfapi_nav', 'MFAPI NAV', 'vendor', 'T3'),
    ('vendor_financials', 'Vendor financials', 'vendor', 'T3'),
    ('yahoo_corporate_actions', 'Yahoo Finance corporate actions', 'secondary', 'T4'),
    ('user_input', 'User input', 'user_input', 'T5');
