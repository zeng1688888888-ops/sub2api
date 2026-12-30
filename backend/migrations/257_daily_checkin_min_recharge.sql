-- Existing sites keep their current rules until an administrator opts in.
ALTER TABLE daily_checkin_settings
    ADD COLUMN IF NOT EXISTS min_recharge_cents INTEGER NOT NULL DEFAULT 0
    CHECK (min_recharge_cents BETWEEN 0 AND 1000000000);
