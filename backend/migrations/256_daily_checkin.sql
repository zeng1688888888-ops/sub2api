-- Opt-in, including on sites which previously used QQ attendance.
-- All reward and budget amounts are integer USD cents.
CREATE TABLE IF NOT EXISTS daily_checkin_settings (
    id SMALLINT PRIMARY KEY CHECK (id = 1),
    enabled BOOLEAN NOT NULL DEFAULT false,
    min_cents INTEGER NOT NULL DEFAULT 1 CHECK (min_cents > 0),
    max_cents INTEGER NOT NULL DEFAULT 5 CHECK (max_cents >= min_cents),
    milestones TEXT NOT NULL DEFAULT '[{"days":3,"cents":10},{"days":7,"cents":30},{"days":15,"cents":50},{"days":30,"cents":300}]',
    monthly_cap_cents INTEGER NOT NULL DEFAULT 0 CHECK (monthly_cap_cents >= 0),
    daily_budget_cents INTEGER NOT NULL DEFAULT 0 CHECK (daily_budget_cents >= 0)
);
INSERT INTO daily_checkin_settings(id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS daily_checkins (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    checked_on DATE NOT NULL,
    source VARCHAR(8) NOT NULL CHECK (source IN ('web','qq','legacy')),
    streak INTEGER NOT NULL CHECK (streak > 0),
    base_cents INTEGER NOT NULL CHECK (base_cents >= 0),
    bonus_cents INTEGER NOT NULL CHECK (bonus_cents >= 0),
    limited BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (user_id, checked_on)
);
CREATE INDEX IF NOT EXISTS daily_checkins_by_day ON daily_checkins (checked_on DESC, user_id);

-- Only the most recent pre-upgrade attendance is known. Preserve the streak
-- and today's claim even after unlinking, without paying anything retroactively.
INSERT INTO daily_checkins(user_id, checked_on, source, streak, base_cents, bonus_cents)
SELECT user_id, checked_on, 'legacy', streak, 0, 0 FROM qq_club_members
WHERE checked_on IS NOT NULL AND streak > 0
ON CONFLICT (user_id, checked_on) DO NOTHING;

-- Running daily spend also includes credits made before a budget was enabled.
CREATE TABLE IF NOT EXISTS daily_checkin_spend (
    checked_on DATE PRIMARY KEY,
    cents BIGINT NOT NULL CHECK (cents >= 0)
);
