-- Run against a disposable database after upgrading to 0001_initial_schema.
BEGIN;

DO $$
DECLARE
    source_id smallint;
    owner_id uuid := gen_random_uuid();
BEGIN
    SELECT id INTO STRICT source_id FROM data_sources WHERE code = 'yahoo_ohlcv';

    INSERT INTO instruments (symbol, name, instrument_type, exchange, data_source_id)
    VALUES ('__schema_check__', 'Schema test fixture', 'stock', 'TEST', source_id);

    INSERT INTO market_prices (symbol, trade_date, open, high, low, close, volume,
        data_source_id, source_file, source_row)
    VALUES ('__schema_check__', DATE '2000-01-01', 10, 12, 8, 11, 100, source_id, 'test', 1);

    IF (SELECT bar_count FROM v_coverage WHERE symbol = '__schema_check__') IS DISTINCT FROM 1 THEN
        RAISE EXCEPTION 'Coverage did not include the inserted price';
    END IF;

    BEGIN
        INSERT INTO market_prices (symbol, trade_date, open, high, low, close, volume,
            data_source_id, source_file, source_row)
        VALUES ('__schema_check__', DATE '2000-01-01', 10, 12, 8, 11, 100, source_id, 'test', 2);
        RAISE EXCEPTION 'Duplicate market bar was accepted';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    BEGIN
        INSERT INTO instruments (symbol, name, instrument_type, exchange)
        VALUES ('__rollback_check__', 'Rollback fixture', 'stock', 'TEST');
        INSERT INTO market_prices (symbol, trade_date, open, high, low, close, volume,
            data_source_id, source_file, source_row)
        VALUES ('__missing_instrument__', DATE '2000-01-01', 10, 12, 8, 11, 100, source_id, 'test', 2);
        RAISE EXCEPTION 'Invalid instrument reference was accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    IF EXISTS (SELECT 1 FROM instruments WHERE symbol = '__rollback_check__') THEN
        RAISE EXCEPTION 'Failed transaction block retained an earlier insert';
    END IF;

    BEGIN
        INSERT INTO market_prices (symbol, trade_date, open, high, low, close, volume,
            data_source_id, source_file, source_row)
        VALUES ('__schema_check__', DATE '2000-01-02', 10, 9, 8, 11, 100, source_id, 'test', 3);
        RAISE EXCEPTION 'Invalid OHLC range was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        INSERT INTO reports (session_id, title, status, analysis_refs, disclaimers, methodology_version)
        VALUES (owner_id, 'Schema test report', 'succeeded', '[]', '[]', 'test');
        RAISE EXCEPTION 'Succeeded report with a missing numeric guard was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        INSERT INTO reports (session_id, title, status, analysis_refs, disclaimers, methodology_version, numeric_guard)
        VALUES (owner_id, 'Schema test report', 'succeeded', '[]', '[]', 'test', '{"violations": 1}');
        RAISE EXCEPTION 'Succeeded report with numeric guard violations was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    INSERT INTO reports (session_id, title, status, analysis_refs, disclaimers, methodology_version, numeric_guard)
    VALUES (owner_id, 'Schema test report', 'succeeded', '[]', '[]', 'test', '{"violations": 0}');

    INSERT INTO users (email) VALUES ('schema-check@example.invalid');
    BEGIN
        INSERT INTO users (email) VALUES ('SCHEMA-CHECK@example.invalid');
        RAISE EXCEPTION 'Case-insensitive duplicate email was accepted';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;
END $$;

ROLLBACK;
