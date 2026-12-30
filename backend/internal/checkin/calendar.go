package checkin

import (
	"context"
	"database/sql"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

type Calendar struct {
	Today                  string      `json:"today"`
	Month                  string      `json:"month"`
	CheckedToday           bool        `json:"checked_today"`
	RechargeShortfallCents int         `json:"recharge_shortfall_cents"`
	Streak                 int         `json:"streak"`
	TotalCents             int64       `json:"total_cents"`
	Days                   int         `json:"days"`
	Rules                  RewardRules `json:"rules"`
	Entries                []Entry     `json:"entries"`
}

// Attendance is shared with the QQ link view. A streak survives until the end
// of the next Beijing day; a visit is not a check-in.
func Attendance(ctx context.Context, db *sql.DB, uid int64, now time.Time) (bool, int, error) {
	day := now.In(Beijing)
	var checked bool
	var streak int
	err := db.QueryRowContext(ctx, `SELECT checked_on=$2,streak FROM daily_checkins
        WHERE user_id=$1 AND checked_on BETWEEN $3 AND $2 ORDER BY checked_on DESC LIMIT 1`,
		uid, day.Format(time.DateOnly), day.AddDate(0, 0, -1).Format(time.DateOnly)).Scan(&checked, &streak)
	if err == sql.ErrNoRows {
		return false, 0, nil
	}
	return checked, streak, err
}

const entryFields = `CAST(d.checked_on AS TEXT),d.source,d.streak,d.base_cents,d.bonus_cents,d.limited`

func entries(rows *sql.Rows, admin bool) ([]Entry, error) {
	defer func() { _ = rows.Close() }()
	list := make([]Entry, 0)
	for rows.Next() {
		var e Entry
		fields := []any{&e.Date, &e.Source, &e.Streak, &e.Base, &e.Bonus, &e.Limited}
		if admin {
			fields = append(fields, &e.UserID, &e.Username, &e.Email)
		}
		if err := rows.Scan(fields...); err != nil {
			return nil, err
		}
		list = append(list, e)
	}
	return list, rows.Err()
}

func (s Store) Calendar(ctx context.Context, uid int64, month string, now time.Time) (Calendar, error) {
	day := now.In(Beijing)
	if month == "" {
		month = day.Format("2006-01")
	}
	start, err := time.Parse("2006-01", month)
	if err != nil || start.Year() < 1 || month > day.Format("2006-01") {
		return Calendar{}, ErrInvalid
	}
	c := Calendar{Today: day.Format(time.DateOnly), Month: month}
	settings, err := s.Settings(ctx)
	c.Rules = settings.RewardRules
	if err != nil {
		return Calendar{}, err
	}
	c.CheckedToday, c.Streak, err = Attendance(ctx, s.DB, uid, now)
	if err != nil {
		return Calendar{}, err
	}
	if c.Rules.Enabled && !c.CheckedToday {
		c.RechargeShortfallCents, err = rechargeShortfall(ctx, s.DB, uid, c.Rules.MinRechargeCents)
		if err != nil {
			return Calendar{}, err
		}
	}
	err = s.DB.QueryRowContext(ctx, `SELECT COUNT(*),COALESCE(SUM(base_cents+bonus_cents),0)
        FROM daily_checkins WHERE user_id=$1 AND source<>'legacy'`, uid).Scan(&c.Days, &c.TotalCents)
	if err != nil {
		return Calendar{}, err
	}
	rows, err := s.DB.QueryContext(ctx, `SELECT `+entryFields+` FROM daily_checkins d
        WHERE user_id=$1 AND checked_on >= $2 AND checked_on < $3 ORDER BY checked_on DESC`,
		uid, start.Format(time.DateOnly), start.AddDate(0, 1, 0).Format(time.DateOnly))
	if err != nil {
		return Calendar{}, err
	}
	c.Entries, err = entries(rows, false)
	return c, err
}

type Report struct {
	Today   string   `json:"today"`
	Date    string   `json:"date"`
	Rules   Settings `json:"rules"`
	Count   int      `json:"count"`
	Spent   int64    `json:"spent_cents"`
	Entries []Entry  `json:"entries"`
	More    bool     `json:"more"`
}

type ReportFilter struct {
	Date string
	User string
}

func (s Store) Report(ctx context.Context, page int, filter ReportFilter, now time.Time) (Report, error) {
	const size = 20
	user := strings.TrimSpace(filter.User)
	if page < 1 || page > 1_000_000 || !utf8.ValidString(user) || utf8.RuneCountInString(user) > 255 || strings.ContainsRune(user, 0) {
		return Report{}, ErrInvalid
	}
	r := Report{Today: now.In(Beijing).Format(time.DateOnly), Date: filter.Date}
	if r.Date == "" {
		r.Date = r.Today
	} else if day, err := time.Parse(time.DateOnly, r.Date); err != nil || day.Year() < 1 || r.Date > r.Today {
		return Report{}, ErrInvalid
	}
	var err error
	r.Rules, err = s.Settings(ctx)
	if err != nil {
		return Report{}, err
	}
	// One predicate for both summary and paginated ledger. Treat wildcard
	// characters as literals in names and email addresses. #ID is exact.
	const from = ` FROM daily_checkins d LEFT JOIN users u ON u.id=d.user_id AND u.deleted_at IS NULL
        WHERE d.checked_on=$1 AND d.source<>'legacy' AND ($2='' OR CAST(d.user_id AS TEXT)=$2
        OR ($3<>'' AND (LOWER(u.username) LIKE LOWER($3) ESCAPE '!' OR LOWER(u.email) LIKE LOWER($3) ESCAPE '!')))`
	pattern := user
	if strings.HasPrefix(user, "#") && len(user) > 1 {
		user, pattern = user[1:], ""
	} else if _, err := strconv.ParseUint(user, 10, 64); err != nil {
		pattern = "%" + strings.NewReplacer("!", "!!", "%", "!%", "_", "!_").Replace(user) + "%"
	}
	err = s.DB.QueryRowContext(ctx, `SELECT COUNT(*),COALESCE(SUM(d.base_cents+d.bonus_cents),0)`+from,
		r.Date, user, pattern).Scan(&r.Count, &r.Spent)
	if err != nil {
		return Report{}, err
	}
	rows, err := s.DB.QueryContext(ctx, `SELECT `+entryFields+`,d.user_id,COALESCE(u.username,''),COALESCE(u.email,'')`+from+
		` ORDER BY d.user_id LIMIT $4 OFFSET $5`, r.Date, user, pattern, size+1, (page-1)*size)
	if err != nil {
		return Report{}, err
	}
	r.Entries, err = entries(rows, true)
	if len(r.Entries) > size {
		r.More = true
		r.Entries = r.Entries[:size]
	}
	return r, err
}
