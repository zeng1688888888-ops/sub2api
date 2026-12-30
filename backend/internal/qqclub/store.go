// Package qqclub owns the optional QQ membership link. It is not a login provider.
package qqclub

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/checkin"
	"github.com/Wei-Shaw/sub2api/internal/config"
	"github.com/redis/go-redis/v9"
)

var (
	ErrCode     = errors.New("invalid or expired binding code")
	ErrBound    = errors.New("already linked")
	ErrWait     = errors.New("please wait before requesting another code")
	ErrNotBound = errors.New("no active membership")
)

// One Redis namespace per deployment/group. Never put the binding code in a key or log.
type Store struct {
	DB      *sql.DB
	Cache   *redis.Client
	GroupID string
	BotID   string
}

func NewStore(db *sql.DB, cache *redis.Client, cfg *config.Config) Store {
	return Store{DB: db, Cache: cache, GroupID: cfg.QQClub.GroupID, BotID: cfg.QQClub.BotID}
}

func (s Store) key(kind, id string) string {
	hash := sha256.Sum256([]byte(id))
	return "qqclub:" + s.GroupID + ":" + kind + ":" + hex.EncodeToString(hash[:])
}

func (s Store) Admit(ctx context.Context, nonce string) (bool, error) {
	// Both ends of the allowed ±60s clock skew must fit inside the nonce TTL.
	return s.Cache.SetNX(ctx, s.key("nonce", nonce), "1", 3*time.Minute).Result()
}

func (s Store) Issue(ctx context.Context, qq string) (string, error) {
	var taken bool
	if err := s.DB.QueryRowContext(ctx, `SELECT EXISTS(SELECT 1 FROM qq_club_members WHERE qq_id=$1)`, qq).Scan(&taken); err != nil {
		return "", err
	}
	if taken {
		return "", ErrBound
	}
	ok, err := s.Cache.SetNX(ctx, s.key("cooldown", qq), "1", 30*time.Second).Result()
	if err != nil {
		return "", err
	}
	if !ok {
		return "", ErrWait
	}
	code := rand.Text()[:12]
	digest := sha256.Sum256([]byte(code))
	err = s.Cache.Set(ctx, s.key("code", qq), hex.EncodeToString(digest[:]), 5*time.Minute).Err()
	return code, err
}

// Wrong guesses must not destroy a different user's pending challenge.
var consume = redis.NewScript(`
if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) end
return 0`)

func (s Store) Bind(ctx context.Context, uid int64, qq, code string) error {
	return s.BindVerified(ctx, uid, qq, code, false)
}

func (s Store) BindVerified(ctx context.Context, uid int64, qq, code string, replace bool) error {
	digest := sha256.Sum256([]byte(code))
	n, err := consume.Run(ctx, s.Cache, []string{s.key("code", qq)}, hex.EncodeToString(digest[:])).Int()
	if err != nil {
		return err
	}
	if n != 1 {
		return ErrCode
	}
	query := `INSERT INTO qq_club_members (user_id,qq_id,bound_at) VALUES ($1,$2,CURRENT_TIMESTAMP)
        ON CONFLICT (user_id) DO UPDATE SET qq_id=excluded.qq_id,bound_at=excluded.bound_at,` + clearPairing + `
        WHERE qq_club_members.qq_id IS NULL`
	if replace {
		query = `UPDATE qq_club_members SET qq_id=$2,bound_at=CURRENT_TIMESTAMP,` + clearPairing + `
            WHERE user_id=$1 AND qq_id IS NOT NULL AND qq_id<>$2`
	}
	result, err := s.DB.ExecContext(ctx, query, uid, qq)
	if err != nil {
		var pg interface{ SQLState() string }
		if errors.As(err, &pg) && pg.SQLState() == "23505" {
			return ErrBound
		}
		return err
	}
	rows, err := result.RowsAffected()
	if err == nil && rows == 0 {
		return ErrBound
	}
	return err
}

func (s Store) Unbind(ctx context.Context, uid int64) error {
	_, err := s.DB.ExecContext(ctx, `UPDATE qq_club_members SET qq_id=NULL,bound_at=NULL,`+clearPairing+` WHERE user_id=$1`, uid)
	return err
}

type Status struct {
	GroupID      string   `json:"group_id"`
	BotID        string   `json:"bot_id,omitempty"`
	Pairing      *Pairing `json:"pairing,omitempty"`
	Bound        bool     `json:"bound"`
	MaskedQQ     string   `json:"masked_qq,omitempty"`
	CheckedToday bool     `json:"checked_today"`
	Streak       int      `json:"streak"`
}

func (s Store) Status(ctx context.Context, uid int64, now time.Time) (Status, error) {
	state := Status{GroupID: s.GroupID, BotID: s.BotID}
	var qq, requestID, phase string
	var until int64
	err := s.DB.QueryRowContext(ctx, `SELECT COALESCE(qq_id,''),COALESCE(pairing_id,''),
        COALESCE(pairing_state,''),COALESCE(pairing_until,0) FROM qq_club_members WHERE user_id=$1`,
		uid).Scan(&qq, &requestID, &phase, &until)
	if errors.Is(err, sql.ErrNoRows) {
		return state, nil
	}
	if err != nil {
		return state, err
	}
	if s.BotID != "" && requestID != "" && until > now.Unix() {
		state.Pairing = &Pairing{ID: requestID, State: phase, ExpiresIn: until - now.Unix()}
	}
	state.Bound = qq != ""
	if state.Bound {
		state.CheckedToday, state.Streak, err = checkin.Attendance(ctx, s.DB, uid, now)
		if err != nil {
			return Status{}, err
		}
	}
	if len(qq) >= 4 {
		state.MaskedQQ = "****" + qq[len(qq)-4:]
	}
	return state, nil
}

// Do not load balances for a status, attendance or invitation request.
const activeBinding = ` FROM users u JOIN qq_club_members m ON m.user_id=u.id
    WHERE m.qq_id=$1 AND u.deleted_at IS NULL AND u.status='active' AND u.role='user'`

func (s Store) Member(ctx context.Context, qq string) (int64, error) {
	var uid int64
	err := s.DB.QueryRowContext(ctx, `SELECT u.id`+activeBinding, qq).Scan(&uid)
	if errors.Is(err, sql.ErrNoRows) {
		err = ErrNotBound
	}
	return uid, err
}

func (s Store) Balance(ctx context.Context, qq string) (float64, error) {
	var balance float64
	err := s.DB.QueryRowContext(ctx, `SELECT u.balance`+activeBinding, qq).Scan(&balance)
	if errors.Is(err, sql.ErrNoRows) {
		err = ErrNotBound
	}
	return balance, err
}
