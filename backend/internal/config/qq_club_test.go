package config

import (
	"crypto/rand"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestQQClubOptIn(t *testing.T) {
	resetViperWithJWTSecret(t)
	t.Setenv("QQ_CLUB_GROUP_ID", "")
	t.Setenv("QQ_CLUB_BOT_ID", "")
	t.Setenv("QQ_CLUB_BOT_SECRET", "")
	cfg, err := Load()
	require.NoError(t, err)
	require.False(t, cfg.QQClub.Enabled())
	cfg.QQClub.GroupID = "2200001"
	require.Error(t, cfg.Validate())
	secret := rand.Text() + rand.Text()
	t.Setenv("QQ_CLUB_GROUP_ID", "2200001")
	t.Setenv("QQ_CLUB_BOT_SECRET", secret)
	cfg, err = Load()
	require.NoError(t, err)
	require.True(t, cfg.QQClub.Enabled())
	t.Setenv("QQ_CLUB_BOT_ID", "1200001")
	cfg, err = Load()
	require.NoError(t, err)
	require.Equal(t, "1200001", cfg.QQClub.BotID)
	cfg.QQClub.BotID = "not-a-qq"
	require.Error(t, cfg.Validate())
}

func TestQQClubMisconfigurationDoesNotBlockWebsite(t *testing.T) {
	resetViperWithJWTSecret(t)
	for _, tt := range []QQClubConfig{
		{GroupID: "2200001"},
		{BotID: "1200001", BotSecret: rand.Text() + rand.Text()},
		{GroupID: "2200001", BotSecret: "too-short"},
		{GroupID: "2200001", BotID: "invalid", BotSecret: rand.Text() + rand.Text()},
	} {
		t.Setenv("QQ_CLUB_GROUP_ID", tt.GroupID)
		t.Setenv("QQ_CLUB_BOT_ID", tt.BotID)
		t.Setenv("QQ_CLUB_BOT_SECRET", tt.BotSecret)
		cfg, err := Load()
		require.NoError(t, err)
		require.Empty(t, cfg.QQClub)
		require.False(t, cfg.QQClub.Enabled())
	}
}
