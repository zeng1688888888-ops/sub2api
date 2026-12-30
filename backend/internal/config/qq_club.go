package config

import (
	"fmt"
	"regexp"
)

// QQClubConfig is a deployment opt-in. The bot key is independent of OneBot and user tokens.
type QQClubConfig struct {
	GroupID   string `mapstructure:"group_id"`
	BotID     string `mapstructure:"bot_id"`
	BotSecret string `mapstructure:"bot_secret" json:"-" yaml:"-"`
}

var qqID = regexp.MustCompile(`^[1-9][0-9]{4,11}$`)
var qqKey = regexp.MustCompile(`^[A-Za-z0-9_-]{32,128}$`)

func (c QQClubConfig) Enabled() bool {
	return qqID.MatchString(c.GroupID) && qqKey.MatchString(c.BotSecret) && (c.BotID == "" || qqID.MatchString(c.BotID))
}

func (c QQClubConfig) Validate() error {
	if (c.GroupID == "" && c.BotSecret == "" && c.BotID == "") || c.Enabled() {
		return nil
	}
	return fmt.Errorf("qq_club requires a numeric group_id, an optional numeric bot_id and a separate 32-128 character base64url bot_secret")
}
