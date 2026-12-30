-- Run with psql -X -f reward-audit.sql on the intended application database.
-- Read-only aggregate checks, last 30 Beijing days including today. No names,
-- individual IDs, contact details, passwords, codes or token values in output.
\set ON_ERROR_STOP on
\pset pager off
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL TIME ZONE 'Asia/Shanghai';
SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '1s';
SELECT current_date - 29 AS period_start, current_date AS period_end;
SELECT EXISTS(SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('public.stardrop_events')
              AND attname='period_id' AND NOT attisdropped) AS has_periods,
       to_regclass('public.daily_checkins') IS NOT NULL AND to_regclass('public.daily_checkin_spend') IS NOT NULL AS has_checkin,
       to_regclass('public.daily_checkin_receipts') IS NOT NULL AS has_receipts,
       to_regclass('public.stardrop_events') IS NOT NULL AND to_regclass('public.stardrop_boxes') IS NOT NULL
         AND to_regclass('public.stardrop_credits') IS NOT NULL AS has_boxes \gset
\if :has_checkin
WITH claims AS (
    SELECT d.checked_on, count(*) AS entries, count(DISTINCT d.user_id) AS people,
           sum(d.base_cents+d.bonus_cents) AS cents,
           count(*) FILTER(WHERE d.streak<>COALESCE(p.streak,0)+1) AS streak_mismatches
      FROM public.daily_checkins d
      LEFT JOIN public.daily_checkins p ON p.user_id=d.user_id AND p.checked_on=d.checked_on-1
     WHERE d.checked_on BETWEEN current_date-29 AND current_date AND d.source<>'legacy'
     GROUP BY d.checked_on
), days AS (
    SELECT checked_on, COALESCE(entries,0) AS entries, COALESCE(entries-people,0) AS duplicates,
           COALESCE(streak_mismatches,0) AS streak_mismatches, COALESCE(c.cents,0) AS paid,
           COALESCE(c.cents,0)<>COALESCE(s.cents,0) AS mismatch
      FROM claims c FULL JOIN public.daily_checkin_spend s USING(checked_on)
     WHERE checked_on BETWEEN current_date-29 AND current_date
)
SELECT COALESCE(sum(entries),0) AS checkins, COALESCE(sum(paid),0) AS checkin_cents,
       COALESCE(sum(duplicates),0) AS repeated_user_days, COALESCE(sum(streak_mismatches),0) AS streak_mismatches,
       count(*) FILTER(WHERE mismatch) AS spend_mismatch_days,
       string_agg(checked_on::text, ', ' ORDER BY checked_on) FILTER(WHERE mismatch) AS review_days FROM days;
\if :has_receipts
SELECT count(*) FILTER(WHERE a.user_id IS NULL) AS checkins_without_snapshot,
       count(*) FILTER(WHERE a.credited_cents <> d.base_cents+d.bonus_cents) AS credit_mismatches,
       count(*) FILTER(WHERE d.base_cents>a.max_cents OR d.bonus_cents>a.expected_bonus_cents OR
              (NOT d.limited AND (d.base_cents<a.min_cents OR d.bonus_cents<>a.expected_bonus_cents))) AS rule_mismatches
  FROM public.daily_checkins d LEFT JOIN public.daily_checkin_receipts a USING(user_id,checked_on)
 WHERE d.checked_on BETWEEN current_date-29 AND current_date AND d.source<>'legacy';
\else
\echo 'No check-in receipt table: historical award ranges cannot be verified.'
\endif
\else
\echo 'No check-in ledger: no conclusion about check-in activity.'
\endif
\if :has_boxes
WITH events AS (
    SELECT e.id, e.code_id, e.processed_at, e.issued, e.available,
           CASE WHEN (e.prior+e.amount)*100<e.first_step_cents THEN 0
                ELSE 1+floor(((e.prior+e.amount)*100-e.first_step_cents)/e.threshold_cents) END AS earned,
           (SELECT count(*) FROM public.stardrop_boxes b WHERE b.event_id=e.id) AS actual
      FROM public.stardrop_events e
     WHERE e.created_at>=current_date-29 AND e.created_at<current_date+1
)
SELECT count(*) AS qualifying_sources, count(*)-count(DISTINCT code_id) AS repeated_sources,
       count(*) FILTER(WHERE processed_at IS NULL) AS pending,
       count(*) FILTER(WHERE processed_at IS NOT NULL AND (issued<>actual OR issued<>least(available,earned))) AS issuance_mismatches
  FROM events;
SELECT count(*) FILTER(WHERE b.opened_at IS NOT NULL) AS opened_in_cohort,
       count(*) FILTER(WHERE (b.opened_at IS NULL)<>(c.box_id IS NULL)) AS credit_mismatches,
       count(*) FILTER(WHERE c.cents NOT BETWEEN e.min_cents AND e.max_cents) AS rule_mismatches,
       count(c.box_id)-count(DISTINCT c.box_id) AS repeated_box_credits
  FROM public.stardrop_boxes b JOIN public.stardrop_events e ON e.id=b.event_id
  LEFT JOIN public.stardrop_credits c ON c.box_id=b.id
 WHERE (b.issued_at>=current_date-29 AND b.issued_at<current_date+1)
    OR (b.opened_at>=current_date-29 AND b.opened_at<current_date+1)
    OR (c.credited_at>=current_date-29 AND c.credited_at<current_date+1);
\if :has_periods
-- Count continuity discrepancies on recent receipts, not on a user's whole
-- balance. Only an uninterrupted succession of carry choices can span periods.
SELECT e.period_id, count(*) AS settled_sources,
       count(*) FILTER(WHERE e.prior IS DISTINCT FROM coalesce(prev.remainder,0)
           OR e.first_step_cents IS DISTINCT FROM
              CASE WHEN prev.remainder>0 THEN prev.next_step_cents ELSE e.threshold_cents END) AS progress_mismatches
  FROM public.stardrop_events e JOIN public.stardrop_settings s ON s.id=e.period_id
  LEFT JOIN LATERAL (
     SELECT p.remainder,p.next_step_cents FROM public.stardrop_events p
      WHERE p.user_id=e.user_id AND p.processed_at IS NOT NULL AND p.period_id>=s.progress_from
        AND (p.period_id,p.id)<(e.period_id,e.id)
      ORDER BY p.period_id DESC,p.id DESC LIMIT 1
  ) prev ON true
 WHERE e.created_at>=current_date-29 AND e.created_at<current_date+1 AND e.processed_at IS NOT NULL
 GROUP BY e.period_id ORDER BY e.period_id;
\endif
\else
\echo 'No stardrop ledger: no conclusion about box activity.'
\endif
ROLLBACK;
