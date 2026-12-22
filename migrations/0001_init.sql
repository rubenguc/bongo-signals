CREATE TABLE IF NOT EXISTS assets (
    symbol          TEXT NOT NULL,
    source          TEXT NOT NULL DEFAULT 'binance_futures',
    name            TEXT,
    kind            TEXT NOT NULL DEFAULT 'crypto',
    timeframes      TEXT NOT NULL DEFAULT '["1h","4h","1d"]',
    zigzag_period   INTEGER,
    price_precision INTEGER,
    enabled         INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (symbol, source)
);

CREATE TABLE IF NOT EXISTS analysis_snapshots (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol                 TEXT NOT NULL,
    interval               TEXT NOT NULL,
    captured_at            INTEGER NOT NULL,
    phase_direction        INTEGER,
    prev_phase_start_price REAL,
    prev_phase_start_time  INTEGER,
    prev_phase_end_price   REAL,
    prev_phase_end_time    INTEGER,
    current_price          REAL,
    price_position         REAL,
    fibo_levels            TEXT,
    pivots                 TEXT,
    rsi                    REAL,
    rsi_divergence         TEXT,
    candle_time            INTEGER,
    UNIQUE (symbol, interval, captured_at)
);

CREATE TABLE IF NOT EXISTS signals (
    id          TEXT PRIMARY KEY,
    symbol      TEXT NOT NULL,
    interval    TEXT NOT NULL,
    candle_time INTEGER NOT NULL,
    direction   TEXT NOT NULL,
    score       INTEGER NOT NULL,
    confluences TEXT NOT NULL,
    created_at  INTEGER NOT NULL
);
