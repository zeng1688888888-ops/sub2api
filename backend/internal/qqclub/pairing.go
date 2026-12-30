package qqclub

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"strconv"
	"time"

	"github.com/redis/go-redis/v9"
)

const clearPairing = `pairing_id=NULL,pairing_hash=NULL,pairing_until=NULL,pairing_state=NULL`
const pairingTTL = 10 * time.Minute

// ID is independent of the secret code. Only the issuing POST returns Code.
type Pairing struct {
	ID        string `json:"id"`
	State     string `json:"state"`
	ExpiresIn int64  `json:"expires_in"`
	Code      string `json:"code,omitempty"`
}

func (s Store) pairingHash(code string) string {
	sum := sha256.Sum256([]byte(s.GroupID + ":" + s.BotID + ":" + code))
	return hex.EncodeToString(sum[:])
}

// Creating a replacement never detaches the previous QQ. A stale tab cannot
// initiate a replacement if it was only authorized for a first-time link.
func (s Store) StartPairing(ctx context.Context, uid int64, replace bool, now time.Time) (Pairing, error) {
	if s.BotID == "" {
		return Pairing{}, ErrCode
	}
	ok, err := s.Cache.SetNX(ctx, s.key("web-cooldown", strconv.FormatInt(uid, 10)), "1", 30*time.Second).Result()
	if err != nil {
		return Pairing{}, err
	}
	if !ok {
		return Pairing{}, ErrWait
	}
	raw := rand.Text()[:16]
	p := Pairing{ID: rand.Text()[:24], State: "pending", ExpiresIn: int64(pairingTTL / time.Second),
		Code: raw[:4] + "-" + raw[4:8] + "-" + raw[8:12] + "-" + raw[12:]}
	query := `INSERT INTO qq_club_members(user_id,pairing_id,pairing_hash,pairing_until,pairing_state)
        VALUES ($1,$2,$3,$4,'pending') ON CONFLICT(user_id) DO UPDATE SET
        pairing_id=excluded.pairing_id,pairing_hash=excluded.pairing_hash,
        pairing_until=excluded.pairing_until,pairing_state='pending' WHERE qq_club_members.qq_id IS NULL`
	if replace {
		query = `UPDATE qq_club_members SET pairing_id=$2,pairing_hash=$3,pairing_until=$4,pairing_state='pending'
            WHERE user_id=$1 AND qq_id IS NOT NULL`
	}
	result, err := s.DB.ExecContext(ctx, query, uid, p.ID, s.pairingHash(p.Code), now.Add(pairingTTL).Unix())
	if err != nil {
		return Pairing{}, err
	}
	n, err := result.RowsAffected()
	if err != nil {
		return Pairing{}, err
	}
	if n != 1 {
		return Pairing{}, ErrBound
	}
	return p, nil
}

func (s Store) CancelPairing(ctx context.Context, uid int64, id string) error {
	_, err := s.DB.ExecContext(ctx, `UPDATE qq_club_members SET `+clearPairing+`
        WHERE user_id=$1 AND pairing_id=$2 AND pairing_state IN ('pending','conflict')`, uid, id)
	return err
}

var privateAttempts = redis.NewScript(`
local n=redis.call('INCR',KEYS[1])
if n==1 then redis.call('EXPIRE',KEYS[1],60) end
return n`)

// Only the authenticated bot supplies qq, from the private event's sender.
// The conditional UPDATE consumes exactly one code even with concurrent deliveries.
func (s Store) CompletePairing(ctx context.Context, qq, code string, now time.Time) error {
	if s.BotID == "" || qq == s.BotID {
		return ErrCode
	}
	attempts, err := privateAttempts.Run(ctx, s.Cache, []string{s.key("private-attempts", qq)}).Int()
	if err != nil {
		return err
	}
	if attempts > 6 {
		return ErrWait
	}
	digest := s.pairingHash(code)
	const match = `pairing_hash=$1 AND pairing_until>$2 AND pairing_state='pending'
        AND EXISTS(SELECT 1 FROM users u WHERE u.id=qq_club_members.user_id
                   AND u.deleted_at IS NULL AND u.status='active' AND u.role='user')`
	result, err := s.DB.ExecContext(ctx, `UPDATE qq_club_members SET qq_id=$3,bound_at=CURRENT_TIMESTAMP,
        pairing_hash=NULL,pairing_state='linked' WHERE `+match+`
        AND NOT EXISTS(SELECT 1 FROM qq_club_members taken WHERE taken.qq_id=$3)`, digest, now.Unix(), qq)
	if err != nil {
		var pg interface{ SQLState() string }
		if !errors.As(err, &pg) || pg.SQLState() != "23505" {
			return err
		}
	} else if n, err := result.RowsAffected(); err != nil {
		return err
	} else if n == 1 {
		return nil
	}
	// A taken number (including the current number) must not be transferable.
	// Make a conflict visible to the website even when QQ cannot deliver a reply.
	result, err = s.DB.ExecContext(ctx, `UPDATE qq_club_members SET pairing_hash=NULL,pairing_state='conflict'
        WHERE `+match, digest, now.Unix())
	if err != nil {
		return err
	}
	n, err := result.RowsAffected()
	if err != nil {
		return err
	}
	if n == 1 {
		return ErrBound
	}
	return ErrCode
}
