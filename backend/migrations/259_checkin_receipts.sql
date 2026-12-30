-- Do not apply today's rules to old attendance. Missing receipts before the
-- cutover are historical, not proof of an incorrect reward.
CREATE TABLE IF NOT EXISTS daily_checkin_receipts (
    user_id BIGINT NOT NULL,
    checked_on DATE NOT NULL,
    min_cents INTEGER NOT NULL,
    max_cents INTEGER NOT NULL,
    expected_bonus_cents INTEGER NOT NULL,
    credited_cents INTEGER NOT NULL,
    PRIMARY KEY(user_id, checked_on),
    FOREIGN KEY(user_id, checked_on) REFERENCES daily_checkins(user_id, checked_on) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS daily_checkin_audit_start (
    id SMALLINT PRIMARY KEY CHECK (id=1),
    started_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO daily_checkin_audit_start(id) VALUES(1) ON CONFLICT DO NOTHING;
