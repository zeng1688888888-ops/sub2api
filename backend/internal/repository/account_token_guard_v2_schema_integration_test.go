//go:build integration

package repository

import (
	"context"
	"database/sql"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/stretchr/testify/require"
)

// Use the migration's real schema without tables from omitted source-project
// features. A private connection and temporary tables keep every write isolated.
func TestAccountTokenGuardV2UpsertWithCredentialOperationsSchema(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	db, err := sql.Open("postgres", integrationDSN)
	require.NoError(t, err)
	db.SetMaxOpenConns(1)
	defer db.Close()
	_, err = db.ExecContext(ctx, `BEGIN`)
	require.NoError(t, err)
	defer db.ExecContext(context.Background(), `ROLLBACK`)
	_, err = db.ExecContext(ctx, `SET LOCAL search_path = pg_temp;
		CREATE TEMP TABLE accounts(id bigint PRIMARY KEY);
		CREATE TEMP TABLE proxies(id bigint PRIMARY KEY);
		INSERT INTO accounts VALUES(101);`)
	require.NoError(t, err)
	migration, err := os.ReadFile("../../migrations/253_openai_credential_operations.sql")
	require.NoError(t, err)
	_, err = db.ExecContext(ctx, strings.ReplaceAll(string(migration), "CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE IF NOT EXISTS"))
	require.NoError(t, err)
	recoveryMigration, err := os.ReadFile("../../migrations/258_guard_automatic_task.sql")
	require.NoError(t, err)
	_, err = db.ExecContext(ctx, string(recoveryMigration))
	require.NoError(t, err)
	_, err = db.ExecContext(ctx, `INSERT INTO openai_oauth_reauth_tasks(id,account_id,status,stage,expected_credentials_hash)
		VALUES(10,101,'failed','failed','synthetic'),(20,101,'succeeded','succeeded','synthetic'),(30,101,'running','starting','synthetic')`)
	require.NoError(t, err)
	repo := NewAccountTokenGuardV2Repository(db)
	require.NoError(t, repo.UpsertAccount(ctx, 101, true, true))
	record, err := repo.GetAccount(ctx, 101)
	require.NoError(t, err)
	require.EqualValues(t, 20, record.LastCountedTaskID, "only terminal task history is considered already counted")
	var automaticTaskID sql.NullInt64
	require.NoError(t, db.QueryRowContext(ctx, `SELECT last_automatic_task_id FROM account_token_guard_v2_accounts WHERE account_id=101`).Scan(&automaticTaskID))
	require.False(t, automaticTaskID.Valid, "existing task history must not qualify as an automatic recovery")
	require.True(t, record.Enabled)
	require.True(t, record.AutoReloginEnabled)
	_, err = db.ExecContext(ctx, `UPDATE account_token_guard_v2_accounts SET relogin_fail_streak=2,auto_relogin_exhausted=TRUE WHERE account_id=101`)
	require.NoError(t, err)
	require.NoError(t, repo.UpsertAccount(ctx, 101, false, false))
	record, err = repo.GetAccount(ctx, 101)
	require.NoError(t, err)
	require.EqualValues(t, 20, record.LastCountedTaskID)
	require.Equal(t, 2, record.ReloginFailStreak, "editing monitoring switches must preserve the failure budget")
	require.True(t, record.AutoReloginExhausted)
	require.False(t, record.Enabled)
	require.False(t, record.AutoReloginEnabled)
	_, err = db.ExecContext(ctx, `ROLLBACK`)
	require.NoError(t, err)
	var removed bool
	require.NoError(t, db.QueryRowContext(ctx, `SELECT to_regclass('pg_temp.account_token_guard_v2_accounts') IS NULL`).Scan(&removed))
	require.True(t, removed, "the schema and writes must be rolled back")
}
