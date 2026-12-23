\pset pager off
SET statement_timeout='25s';
BEGIN READ ONLY;
\echo == learner-day feasibility, 30 days
WITH d AS (SELECT user_id, activity_date, sum(xp) xp, count(*) FILTER (WHERE activity_type='lesson') lessons, count(DISTINCT activity_type) kinds FROM course_xp_events WHERE created_at > now()-interval '30 days' GROUP BY 1,2)
SELECT count(*) learner_days, percentile_disc(ARRAY[0.25,0.5,0.75,0.9]) WITHIN GROUP (ORDER BY xp) xp_q, percentile_disc(ARRAY[0.25,0.5,0.75,0.9]) WITHIN GROUP (ORDER BY lessons) lessons_q, count(*) FILTER (WHERE lessons>=2) days_2plus, count(*) FILTER (WHERE kinds>=2) days_2kinds FROM d;
\echo == active days per learner, 30 days
WITH u AS (SELECT user_id, count(DISTINCT activity_date) dd FROM course_xp_events WHERE created_at > now()-interval '30 days' GROUP BY 1)
SELECT count(*) learners, count(*) FILTER (WHERE dd=1) one_day, count(*) FILTER (WHERE dd BETWEEN 2 AND 4) d2_4, count(*) FILTER (WHERE dd BETWEEN 5 AND 9) d5_9, count(*) FILTER (WHERE dd>=10) d10plus FROM u;
\echo == practice-like events
SELECT event_name, count(*) n, count(DISTINCT user_id) users FROM course_miniapp_events WHERE created_at > now()-interval '30 days' AND event_name ~* '(test|practice|dict|mistake|pron|voice|phrase|recog|screen|tab)' GROUP BY 1 ORDER BY 3 DESC LIMIT 20;
ROLLBACK;
BEGIN READ ONLY;
\echo == referrals
SELECT status, count(*) FROM referrals GROUP BY 1 ORDER BY 2 DESC;
\echo == pairs where both studied in the last 7 days
WITH a AS (SELECT DISTINCT user_id FROM course_xp_events WHERE created_at > now()-interval '7 days')
SELECT count(*) pairs FROM referrals r JOIN a x ON x.user_id=r.referrer_user_id JOIN a y ON y.user_id=r.invited_user_id;
ROLLBACK;
