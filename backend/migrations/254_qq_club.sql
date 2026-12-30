-- QQ membership does not grant login rights. Unlinking clears the QQ identifier,
-- not the user's attendance, so rebinding cannot reset today's check-in.
CREATE TABLE IF NOT EXISTS qq_club_members (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    qq_id VARCHAR(12) UNIQUE,
    bound_at TIMESTAMPTZ,
    checked_on DATE,
    streak INTEGER NOT NULL DEFAULT 0 CHECK (streak >= 0),
    CHECK ((qq_id IS NULL) = (bound_at IS NULL))
);
