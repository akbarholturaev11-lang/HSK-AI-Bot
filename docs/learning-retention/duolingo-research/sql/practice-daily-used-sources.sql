\pset pager off
SET statement_timeout='25s';
BEGIN READ ONLY;
\echo == source / section columns
SELECT source, left(regexp_replace(coalesce(dedupe_key,''),'[0-9]+','#','g'),40) k, (payload_json IS NULL) nopayload, count(*) n, count(DISTINCT user_id) users, count(DISTINCT user_id) FILTER (WHERE created_at > now()-interval '7 days') u7 FROM course_miniapp_events WHERE event_name='practice_daily_used' AND created_at > now()-interval '30 days' GROUP BY 1,2,3 ORDER BY 5 DESC LIMIT 14;
ROLLBACK;
BEGIN READ ONLY;
SELECT DISTINCT left(regexp_replace(payload_json,'[0-9]{3,}','#','g'),110) sample FROM course_miniapp_events WHERE event_name='practice_daily_used' AND created_at > now()-interval '3 days' LIMIT 6;
ROLLBACK;
