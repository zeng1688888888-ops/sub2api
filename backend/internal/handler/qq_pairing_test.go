package handler

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"

	"github.com/Wei-Shaw/sub2api/internal/qqclub"
	"github.com/stretchr/testify/require"
)

func TestQQClubPairingOwnershipAndExpiry(t *testing.T) {
	h, r, cache := qqFixture(t)
	s, ctx, now := h.members, t.Context(), time.Now()
	const path = "/api/v1/user/qq-binding"
	w := httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodPost, path+"/pairing", bytes.NewBufferString(`{"replace":false,"user_id":2}`)))
	require.Equal(t, 200, w.Code)
	require.Equal(t, "no-store", w.Header().Get("Cache-Control"))
	var env struct {
		Data qqclub.Pairing `json:"data"`
	}
	require.NoError(t, json.Unmarshal(w.Body.Bytes(), &env))
	p := env.Data
	require.Regexp(t, qqPairingCode, p.Code)
	require.Regexp(t, qqPairingID, p.ID)
	require.EqualValues(t, 600, p.ExpiresIn)
	w = httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, path, nil))
	require.NotContains(t, w.Body.String(), p.Code)
	require.NotContains(t, w.Body.String(), "pairing_hash")
	require.Contains(t, w.Body.String(), p.ID)
	require.Contains(t, w.Body.String(), `"bot_id":"1200001"`)
	_, err := s.StartPairing(ctx, 1, false, now)
	require.ErrorIs(t, err, qqclub.ErrWait)
	require.NoError(t, s.CancelPairing(ctx, 2, p.ID))
	other, err := s.Status(ctx, 2, now)
	require.NoError(t, err)
	require.Nil(t, other.Pairing)
	state, err := s.Status(ctx, 1, now)
	require.NoError(t, err)
	require.Equal(t, p.ID, state.Pairing.ID)
	require.ErrorIs(t, s.CompletePairing(ctx, "3200001", p.Code, now.Add(11*time.Minute)), qqclub.ErrCode)
	cache.FastForward(31 * time.Second)
	p2, err := s.StartPairing(ctx, 1, false, now)
	require.NoError(t, err)
	require.NoError(t, s.CancelPairing(ctx, 1, p.ID))
	require.ErrorIs(t, s.CompletePairing(ctx, "3200001", p.Code, now), qqclub.ErrCode)
	otherBot := s
	otherBot.BotID = "1200009"
	require.ErrorIs(t, otherBot.CompletePairing(ctx, "3200001", p2.Code, now), qqclub.ErrCode)
	require.NoError(t, s.CancelPairing(ctx, 1, p2.ID))
	require.ErrorIs(t, s.CompletePairing(ctx, "3200001", p2.Code, now), qqclub.ErrCode)
	cache.FastForward(31 * time.Second)
	p3, err := s.StartPairing(ctx, 1, false, now)
	require.NoError(t, err)
	fallback, err := s.Issue(ctx, "3200002")
	require.NoError(t, err)
	require.NoError(t, s.Bind(ctx, 1, "3200002", fallback))
	require.ErrorIs(t, s.CompletePairing(ctx, "3200001", p3.Code, now), qqclub.ErrCode)
}

func TestQQClubPairingReplaceAndUnbind(t *testing.T) {
	h, _, cache := qqFixture(t)
	s, ctx, now := h.members, t.Context(), time.Now()
	start := func(uid int64, replace bool) qqclub.Pairing {
		cache.FastForward(31 * time.Second)
		p, err := s.StartPairing(ctx, uid, replace, now)
		require.NoError(t, err)
		return p
	}
	require.NoError(t, s.CompletePairing(ctx, "3200001", start(1, false).Code, now))
	_, _, err := h.checkin.store.Claim(ctx, 0, "3200001", now)
	require.NoError(t, err)
	require.NoError(t, s.CompletePairing(ctx, "3200002", start(2, false).Code, now))
	_, err = s.StartPairing(ctx, 1, false, now)
	require.ErrorIs(t, err, qqclub.ErrBound)
	p := start(1, true)
	require.ErrorIs(t, s.CompletePairing(ctx, "3200002", p.Code, now), qqclub.ErrBound)
	state, err := s.Status(ctx, 1, now)
	require.NoError(t, err)
	require.Equal(t, "conflict", state.Pairing.State)
	require.NoError(t, s.CancelPairing(ctx, 1, p.ID))
	state, err = s.Status(ctx, 1, now)
	require.NoError(t, err)
	require.Nil(t, state.Pairing)
	require.Equal(t, "****0001", state.MaskedQQ)
	require.ErrorIs(t, s.CompletePairing(ctx, "3200003", p.Code, now), qqclub.ErrCode)
	p = start(1, true)
	uid, err := s.Member(ctx, "3200001")
	require.NoError(t, err)
	require.EqualValues(t, 1, uid)
	require.NoError(t, s.CompletePairing(ctx, "3200003", p.Code, now))
	state, err = s.Status(ctx, 1, now)
	require.NoError(t, err)
	require.Equal(t, "linked", state.Pairing.State)
	require.Equal(t, "****0003", state.MaskedQQ)
	require.True(t, state.CheckedToday)
	_, err = s.Balance(ctx, "3200001")
	require.ErrorIs(t, err, qqclub.ErrNotBound)
	p = start(1, true)
	require.NoError(t, s.Unbind(ctx, 1))
	require.ErrorIs(t, s.CompletePairing(ctx, "3200004", p.Code, now), qqclub.ErrCode)
	state, err = s.Status(ctx, 1, now)
	require.NoError(t, err)
	require.False(t, state.Bound)
	require.Nil(t, state.Pairing)
}

func TestQQClubSingleUsePrivatePairing(t *testing.T) {
	h, _, _ := qqFixture(t)
	s, ctx, now := h.members, t.Context(), time.Now()
	p, err := s.StartPairing(ctx, 1, false, now)
	require.NoError(t, err)
	var wg sync.WaitGroup
	results := make(chan error, 2)
	for _, qq := range []string{"3200001", "3200002"} {
		wg.Go(func() { results <- s.CompletePairing(ctx, qq, p.Code, now) })
	}
	wg.Wait()
	close(results)
	successes := 0
	for err := range results {
		if err == nil {
			successes++
		} else {
			require.ErrorIs(t, err, qqclub.ErrCode)
		}
	}
	require.Equal(t, 1, successes)
	for range 6 {
		require.ErrorIs(t, s.CompletePairing(ctx, "3200003", p.Code, now), qqclub.ErrCode)
	}
	require.ErrorIs(t, s.CompletePairing(ctx, "3200003", p.Code, now), qqclub.ErrWait)
}
