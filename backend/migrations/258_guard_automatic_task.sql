-- Only tasks explicitly scheduled by the guard may restore scheduling.
-- Historical and manual tasks deliberately have no matching ID.
ALTER TABLE account_token_guard_v2_accounts
    ADD COLUMN IF NOT EXISTS last_automatic_task_id BIGINT;
