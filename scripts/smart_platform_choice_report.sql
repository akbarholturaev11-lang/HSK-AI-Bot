-- D43: does the platform choice show more reminders and bring more people back
-- the same day? Read-only. Only accounts that have both a working Telegram and
-- an Android app they opened are compared: `opened` against the others.
--
--   psql "$READ_ONLY_URL" -v percent=10 \
--     -v first_day="'2027-01-11'" -v last_day="'2027-01-17'" \
--     -f scripts/smart_platform_choice_report.sql
--
-- due_days          days whose reminder reached its time (a lesson before it,
--                   an OFF or another guard is not one of them)
-- shown             Telegram or Web Push accepted it, or the phone reported it posted
-- studied_after     XP later on the same local day
-- silent_reserve    the phone never asked in time, Telegram got the day
-- refused_reserve   the phone could not show it, Telegram got the day
-- phone_no_answer   the phone took the grant and never answered (never resent)
WITH people AS (
    SELECT u.id AS user_id,
           (('x' || substr(encode(sha256(convert_to('hsk-smart-platform-choice-v1:' || u.id, 'UTF8')),
               'hex'), 1, 8))::bit(32)::bigint % 100) < CAST(:percent AS integer) AS opened
    FROM users u
    WHERE u.telegram_id > 0 AND u.bot_blocked_at IS NULL
      AND EXISTS (SELECT 1 FROM desktop_devices d JOIN smart_reminder_capabilities c ON c.device_id = d.id
                  WHERE d.user_id = u.id AND d.platform = 'android' AND d.revoked_at IS NULL
                    AND c.study_notifications_allowed)
      AND EXISTS (SELECT 1 FROM course_miniapp_events e
                  WHERE e.user_id = u.id AND e.event_name = 'android_app_opened'
                    AND e.created_at >= CAST(:first_day AS date) - 7
                    AND e.created_at < CAST(:last_day AS date) + 1)
), days AS (
    SELECT p.opened, j.user_id, j.id, j.day_end_utc,
           min(a.started_at) FILTER (WHERE a.state IN ('provider_accepted', 'client_posted_unverified')) AS shown_at,
           bool_or(a.reason_code = 'android_silent_reserve') AS silent,
           bool_or(a.channel = 'android' AND a.state = 'confirmed_not_displayed')
               AND bool_or(a.channel = 'telegram') AS refused,
           bool_or(a.channel = 'android' AND a.state IN ('in_flight', 'unknown')) AS no_answer
    FROM people p
    JOIN smart_reminder_jobs j ON j.user_id = p.user_id
    LEFT JOIN smart_reminder_attempts a ON a.job_id = j.id
    WHERE j.category = 'study' AND j.selected_channel IS NOT NULL
      AND j.local_day BETWEEN CAST(:first_day AS date) AND CAST(:last_day AS date)
    GROUP BY p.opened, j.user_id, j.id, j.day_end_utc, j.state
    HAVING j.state <> 'cancelled' OR count(a.id) > 0
)
SELECT opened,
       count(DISTINCT user_id) AS accounts,
       count(*) AS due_days,
       count(shown_at) AS shown,
       round(100.0 * count(shown_at) / count(*), 1) AS shown_pct,
       count(*) FILTER (WHERE studied) AS studied_after,
       round(100.0 * count(*) FILTER (WHERE studied) / count(*), 1) AS studied_pct,
       count(*) FILTER (WHERE silent) AS silent_reserve,
       count(*) FILTER (WHERE refused) AS refused_reserve,
       count(*) FILTER (WHERE no_answer) AS phone_no_answer
FROM (SELECT d.*, EXISTS (SELECT 1 FROM course_xp_events x WHERE x.user_id = d.user_id
          AND x.created_at >= d.shown_at AND x.created_at < d.day_end_utc) AS studied
      FROM days d) counted
GROUP BY opened
ORDER BY opened DESC;
