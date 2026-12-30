-- Preserve the original single campaign as period 1. Only the newest draft,
-- running or paused period can receive new qualifications. An ended period is
-- retained for settlement, opening and reconciliation, never reopened.
ALTER TABLE stardrop_settings DROP CONSTRAINT IF EXISTS stardrop_settings_id_check;
ALTER TABLE stardrop_supply DROP CONSTRAINT IF EXISTS stardrop_supply_id_check;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid='stardrop_settings'::regclass
               AND attname='id' AND atttypid='smallint'::regtype) THEN
        ALTER TABLE stardrop_settings ALTER COLUMN id TYPE BIGINT;
        ALTER TABLE stardrop_supply ALTER COLUMN id TYPE BIGINT;
        ALTER TABLE stardrop_supply ADD CONSTRAINT stardrop_supply_period_fk
            FOREIGN KEY (id) REFERENCES stardrop_settings(id);
    END IF;
END $$;

ALTER TABLE stardrop_settings
    ADD COLUMN IF NOT EXISTS name VARCHAR(40) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS paused_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS ended_at TIMESTAMPTZ CHECK (ended_at IS NULL OR NOT enabled),
    -- Earliest period whose unspent progress may be used, inclusive. This
    -- lets a participant skip periods without copying balances on rollover.
    ADD COLUMN IF NOT EXISTS progress_from BIGINT NOT NULL DEFAULT 1 CHECK (progress_from BETWEEN 1 AND id);
CREATE UNIQUE INDEX IF NOT EXISTS stardrop_single_current ON stardrop_settings ((1)) WHERE ended_at IS NULL;

ALTER TABLE stardrop_events ADD COLUMN IF NOT EXISTS period_id BIGINT NOT NULL DEFAULT 1 REFERENCES stardrop_settings(id);
ALTER TABLE stardrop_events ALTER COLUMN period_id DROP DEFAULT;
CREATE INDEX IF NOT EXISTS stardrop_events_period_user ON stardrop_events(period_id,user_id,id DESC);
CREATE INDEX IF NOT EXISTS stardrop_events_progress ON stardrop_events(user_id,period_id DESC,id DESC) WHERE processed_at IS NOT NULL;

-- 260 had no start timestamp. Use first evidence if available; otherwise
-- record migration time only for a campaign that was actually running.
UPDATE stardrop_settings SET started_at=COALESCE(
    (SELECT min(created_at) FROM stardrop_events WHERE period_id=1),
    CASE WHEN enabled THEN CURRENT_TIMESTAMP END)
WHERE id=1 AND started_at IS NULL;
