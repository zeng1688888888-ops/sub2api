-- Keep the pending challenge on the membership row: replacing a QQ, consuming
-- the challenge and retaining the attendance record are one atomic update.
ALTER TABLE qq_club_members ADD COLUMN IF NOT EXISTS pairing_id VARCHAR(32);
ALTER TABLE qq_club_members ADD COLUMN IF NOT EXISTS pairing_hash VARCHAR(64);
ALTER TABLE qq_club_members ADD COLUMN IF NOT EXISTS pairing_until BIGINT;
ALTER TABLE qq_club_members ADD COLUMN IF NOT EXISTS pairing_state VARCHAR(12);
CREATE UNIQUE INDEX IF NOT EXISTS qq_club_pending_code ON qq_club_members(pairing_hash) WHERE pairing_hash IS NOT NULL;
