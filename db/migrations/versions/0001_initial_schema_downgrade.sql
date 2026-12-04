DROP VIEW v_coverage, v_anomaly_summary, v_metric_pairs, v_latest_metric;

DROP TABLE claim_corpus_items, reports, anomalies, financial_claims, analysis_results,
    uploaded_content, financial_metrics, document_pages, company_documents, fund_nav,
    fund_schemes, corporate_actions, market_prices, instruments, users, data_sources;

DROP TYPE text_source, source_tier, anomaly_class, anomaly_test, job_status, engine_code,
    verdict, claim_category, verification_status, statement_type, basis_code, unit_code,
    metric_code, extraction_status, doc_type, action_type, adjustment_status, instrument_type;
