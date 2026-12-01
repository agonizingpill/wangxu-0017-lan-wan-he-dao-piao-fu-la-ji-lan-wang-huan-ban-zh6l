-- Forecast rows are immutable credentials: each keeps the exact sample it was
-- computed from, so a later patrol correction never rewrites the past estimate.
ALTER TABLE load_forecasts
    ADD COLUMN IF NOT EXISTS sample jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS daily_kg numeric(10,6);

-- Fast lookup of the credential that matches the current sample of a window.
CREATE INDEX IF NOT EXISTS load_forecasts_window
    ON load_forecasts(net, through_on, days, horizon_days, alpha);
