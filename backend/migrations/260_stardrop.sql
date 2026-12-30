-- One opt-in campaign. The on/off switch is a pause, never a counter reset.
CREATE TABLE IF NOT EXISTS stardrop_settings (
    id SMALLINT PRIMARY KEY CHECK(id=1),
    version BIGINT NOT NULL DEFAULT 1,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    codes_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    admin_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    threshold_cents INT NOT NULL DEFAULT 1000 CHECK(threshold_cents BETWEEN 1 AND 1000000000),
    min_cents INT NOT NULL DEFAULT 10 CHECK(min_cents>0),
    max_cents INT NOT NULL DEFAULT 40 CHECK(max_cents BETWEEN min_cents AND 1000000),
    user_limit INT NOT NULL DEFAULT 10 CHECK(user_limit BETWEEN 1 AND 100),
    total_limit INT NOT NULL DEFAULT 500 CHECK(total_limit BETWEEN 1 AND 1000000)
);
INSERT INTO stardrop_settings(id) VALUES(1) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS stardrop_supply (
    id SMALLINT PRIMARY KEY CHECK(id=1), issued INT NOT NULL DEFAULT 0 CHECK(issued>=0)
);
INSERT INTO stardrop_supply(id) VALUES(1) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS stardrop_codes (
    code_id BIGINT PRIMARY KEY REFERENCES redeem_codes(id) ON DELETE CASCADE
);

-- A source is a used platform balance code or an explicitly selected admin
-- deposit. Keep its evidence even if a used code is later purged. Never store
-- the code string here. Pending rows can be retried with their original rules.
CREATE TABLE IF NOT EXISTS stardrop_events (
    id BIGSERIAL PRIMARY KEY,
    code_id BIGINT NOT NULL UNIQUE,
    user_id BIGINT NOT NULL REFERENCES users(id),
    source TEXT NOT NULL CHECK(source IN ('balance','admin_balance')),
    amount NUMERIC(20,8) NOT NULL CHECK(amount>0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    version BIGINT NOT NULL,
    threshold_cents INT NOT NULL CHECK(threshold_cents>0),
    min_cents INT NOT NULL CHECK(min_cents>0), max_cents INT NOT NULL CHECK(max_cents>=min_cents),
    user_limit INT NOT NULL, total_limit INT NOT NULL,
    prior NUMERIC(20,8), first_step_cents INT, remainder NUMERIC(20,8), next_step_cents INT,
    available INT, issued INT CHECK(issued BETWEEN 0 AND 100),
    processed_at TIMESTAMPTZ,
    UNIQUE(id,user_id)
);
CREATE INDEX IF NOT EXISTS stardrop_events_user ON stardrop_events(user_id,id DESC);
CREATE INDEX IF NOT EXISTS stardrop_events_time ON stardrop_events(created_at);
CREATE INDEX IF NOT EXISTS stardrop_pending ON stardrop_events(user_id,id) WHERE processed_at IS NULL;
CREATE TABLE IF NOT EXISTS stardrop_boxes (
    id BIGSERIAL PRIMARY KEY,
    event_id BIGINT NOT NULL, user_id BIGINT NOT NULL,
    ordinal INT NOT NULL CHECK(ordinal BETWEEN 1 AND 100),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    opened_at TIMESTAMPTZ,
    FOREIGN KEY(event_id,user_id) REFERENCES stardrop_events(id,user_id),
    UNIQUE(event_id,ordinal), UNIQUE(id,user_id)
);
CREATE INDEX IF NOT EXISTS stardrop_boxes_user ON stardrop_boxes(user_id,id DESC);
CREATE INDEX IF NOT EXISTS stardrop_boxes_opened ON stardrop_boxes(opened_at) WHERE opened_at IS NOT NULL;
CREATE TABLE IF NOT EXISTS stardrop_credits (
    box_id BIGINT PRIMARY KEY, user_id BIGINT NOT NULL,
    cents INT NOT NULL CHECK(cents>0),
    credited_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(box_id,user_id) REFERENCES stardrop_boxes(id,user_id)
);
