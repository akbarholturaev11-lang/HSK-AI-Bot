"""Local backend for the Android lab tests and measurements (NXT-001 3.2-3.7).

Five commands, all run from the repository root with the project virtualenv:

    serve     The real app.main routes over TLS for an emulator, without bot
              polling or schedulers, with a random unusable bot token and no
              payment, AI or push credentials. Logs one ``START`` line when
              a request arrives, one ``REQ`` line when it is answered and one
              ``BYTES`` line with its payload size.
              ``--adaptive`` turns on the in-lesson personal review.
              ``--hold-file F``: while F exists, a request whose path starts
              with one of F's lines waits until F is removed (at most 60 s),
              the "server held" case of the 1.3-style timings.
    approver  Stands in for the bot's Telegram confirmation. It follows the
              device log and, for each ``HskLab: approve <telegram id> <name>``
              line a lab test writes, approves the newest pending Android link
              request as that synthetic account and names it.
    seed-mistakes
              Records wrong answers on real lesson cards for a lab account,
              through the same service a finished lesson uses, so Mistakes
              review and the personal review have something to ask.
    presence  Gives a lab account the streak days, freeze, repair window, long
              break and study time of one home presence state, so the widgets
              and the state icon can be seen with the server's own answer.
              ``--study-time none`` leaves the time unknown and forgets the
              day's shown moments, so the first-day streak screen asks for it
              (docs/smart-reminders/panda-widgets-icons/DEVICE_QA_TASK.md).
    quests    Puts a lab account where a Quests chest would take days to
              reach: a new day, a finished week, the month's last chest,
              yesterday's chest or a full freeze reserve. With ``--friend-id``
              two lab accounts become friends and share the week: one waits
              for an answer, the goal is full without the friend, or the
              shared chest is ready
              (docs/learning-retention/course-quests/DEVICE_QA_TASK.md).

Only synthetic Telegram ids in LAB_ID_RANGE are accepted. The database must
be a scratch Postgres on loopback; see android/README.md, "Lab".
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import re
import secrets
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LAB_ID_RANGE = range(990_000_000, 990_001_000)
APPROVE_LINE = re.compile(r"HskLab[^:]*: approve (\d+) (.+)$")


def _configure(database_url: str, signing_secret: str) -> None:
    if "@127.0.0.1:" not in database_url and "@localhost:" not in database_url:
        raise SystemExit("the lab backend only runs against a loopback scratch database")
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    os.environ["DATABASE_URL"] = database_url
    os.environ["BOT_TOKEN"] = "100000001:" + secrets.token_urlsafe(32)
    os.environ["DESKTOP_AUTH_SIGNING_SECRET"] = signing_secret
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANDROID_FCM_SERVICE_ACCOUNT_JSON",
                "GOOGLE_DESKTOP_CLIENT_SECRET", "LAVA_API_KEY", "REDIS_URL"):
        os.environ.pop(key, None)


def _lab_account(telegram_id: int) -> int:
    if telegram_id not in LAB_ID_RANGE:
        raise SystemExit(f"{telegram_id} is not a lab account id")
    return telegram_id


def serve(args: argparse.Namespace) -> None:
    _configure(args.database_url, args.signing_secret.read_text().strip())
    if args.adaptive:
        os.environ["COURSE_ADAPTIVE_ENABLED"] = "true"
        os.environ["COURSE_ADAPTIVE_ROLLOUT_PERCENT"] = "100"
    import uvicorn

    from app.db.session import engine, init_db
    from app.main import _seed_lessons, app

    @asynccontextmanager
    async def lifespan(_app):
        await init_db()
        await _seed_lessons()
        try:
            yield
        finally:
            await engine.dispose()

    app.router.lifespan_context = lifespan
    log = logging.getLogger("lab.requests")

    @app.middleware("http")
    async def count_requests(request, call_next):
        # Arrival time, so a timing can tell server time from client time.
        log.info("START %s %s", request.method, request.url.path)
        await _held(args.hold_file, request.url.path, log)
        response = await call_next(request)
        key = f"{request.method} {request.url.path} {response.status_code}"
        # Counted when the handler answers, so a call abandoned mid-body still counts.
        log.info("REQ %s", key)
        sent = int(request.headers.get("content-length") or 0)
        original = response.body_iterator

        async def counted():
            received = 0
            async for chunk in original:
                received += len(chunk)
                yield chunk
            # Application payload after compression; TLS and headers excluded.
            log.info("BYTES %s up=%d down=%d", key, sent, received)

        response.body_iterator = counted()
        return response

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    uvicorn.run(
        app, host=args.host, port=args.port, log_level="info", access_log=False,
        ssl_certfile=str(args.tls_dir / "server.pem"), ssl_keyfile=str(args.tls_dir / "server.key"),
        # Above OkHttp's pooled-connection reuse in a measured run; uvicorn's
        # 5 s default closes idle HTTP/1.1 sockets that the app then reuses.
        timeout_keep_alive=75,
    )


async def _held(hold_file: Path | None, path: str, log: logging.Logger) -> None:
    """Waits while ``hold_file`` exists and lists a prefix of ``path``."""
    def holds() -> bool:
        try:
            prefixes = [line.strip() for line in hold_file.read_text().splitlines() if line.strip()]
        except OSError:
            return False
        return any(path.startswith(prefix) for prefix in prefixes)

    if hold_file is None or not holds():
        return
    log.info("HOLD %s", path)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 60
    while holds() and loop.time() < deadline:
        await asyncio.sleep(0.02)
    log.info("RELEASE %s", path)


async def _seed_mistakes(telegram_id: int, level: str, lesson_order: int, count: int) -> str:
    from sqlalchemy import select

    from app.db.models.user import User
    from app.db.session import async_session_maker, engine
    from app.services.course_lesson_mistake_material_service import CourseLessonMistakeMaterialService
    from app.services.course_mistake_service import CourseMistakeService

    try:
        async with async_session_maker() as session:
            user = (await session.execute(select(User).where(User.telegram_id == telegram_id))).scalar_one()
            items: list[dict] = []
            for section in range(1, 9):
                for card in range(1, 21):
                    ref = f"lesson:{level}:{lesson_order}:section:{section}:card:{card}"
                    # The first choice that is wrong for this card; correct ones are dropped.
                    items += CourseLessonMistakeMaterialService.canonicalize_items(
                        level=level, lesson_order=lesson_order, lang=user.language or "uz",
                        items=[{"material_ref": ref, "selected_index": i} for i in range(4)])
                    if len(items) >= count:
                        break
                if len(items) >= count:
                    break
            recorded = await CourseMistakeService(session).record_items(
                user, items[:count], source="lesson", level=level, lesson_order=lesson_order)
            await session.commit()
            return f"recorded {recorded} mistakes from {level} lesson {lesson_order} for {telegram_id}"
    finally:
        await engine.dispose()


def seed_mistakes(args: argparse.Namespace) -> None:
    _configure(args.database_url, args.signing_secret.read_text().strip())
    print(asyncio.run(_seed_mistakes(_lab_account(args.telegram_id), args.level, args.lesson, args.count)))


# state -> streak on the profile, days since the last lesson, freezes, Pro.
PRESENCE_STATES = {
    "empty": (0, None, 0, False),        # nothing learned yet
    "kept": (4, 1, 0, False),            # yesterday kept; the clock decides calm..final
    "secured": (5, 0, 0, False),         # today's lesson is done
    "frozen": (5, 2, 1, False),          # one missed day, one freeze covers it
    "repairable": (12, 2, 0, True),      # one missed day, no freeze, Pro window open
    "broken": (9, 4, 0, False),          # lost a few days ago
    "away-week": (6, 10, 0, False),
    "away-month": (6, 40, 0, False),
    "away-season": (6, 120, 0, False),
}


async def _presence(telegram_id: int, state: str, zone_name: str, study_time: str | None) -> str:
    from datetime import datetime, time, timedelta, timezone
    from zoneinfo import ZoneInfo

    from sqlalchemy import text

    from app.db.models.user import User
    from app.db.session import async_session_maker, engine
    from app.services.course_miniapp_profile_service import (
        COURSE_FOUNDATION_ID, COURSE_FOUNDATION_VERSION, CourseMiniAppProfileService)

    streak, gap, freezes, pro = PRESENCE_STATES[state]
    zone, now = ZoneInfo(zone_name), datetime.now(timezone.utc)
    today = now.astimezone(zone).date()
    last = None if gap is None else today - timedelta(days=gap)
    try:
        async with async_session_maker() as session:
            user_id = (await session.execute(text("select id from users where telegram_id = :t"),
                                             {"t": telegram_id})).scalar_one()
            await session.execute(text("delete from course_xp_events where user_id = :u"), {"u": user_id})
            for back in range(streak if last else 0):
                day = last - timedelta(days=back)
                # Just after local midnight, so today's lesson is never in the future.
                at = datetime.combine(day, time(0, 1), zone)
                await session.execute(text(
                    "insert into course_xp_events (user_id, activity_type, activity_ref, xp, activity_date, "
                    "week_start, created_at) values (:u, 'lesson', :ref, 20, :d, :w, :at)"),
                    {"u": user_id, "ref": f"lab-presence:{day}", "d": day,
                     "w": day - timedelta(days=day.weekday()), "at": min(at.astimezone(timezone.utc), now)})
            changed = await session.execute(text(
                "update course_miniapp_profiles set current_streak = :s, longest_streak = greatest(longest_streak, :s), "
                "xp_total = :xp, last_activity_date = :last, streak_freezes = :f, streak_freeze_state = null "
                "where user_id = :u"), {"s": streak, "xp": 20 * streak, "last": last, "f": freezes, "u": user_id})
            if changed.rowcount != 1:
                raise SystemExit("open Course once with this account first; it has no course profile yet")
            # Only a paid account gets the repair offer; the other states are drawn for a free one.
            await session.execute(text(
                "update users set status = :status, payment_status = :paid, start_date = :start, end_date = :end, "
                "pro_trial_ends_at = null where id = :u"),
                {"u": user_id, "status": "active" if pro else "free", "paid": "approved" if pro else "none",
                 "start": now if pro else None, "end": now + timedelta(days=2) if pro else None})
            await session.execute(text(
                "insert into smart_reminder_preferences (user_id, master_enabled, time_mode, manual_time_local, "
                "timezone_name, revision) values (:u, true, :mode, :at, :zone, 1) "
                "on conflict (user_id) do update set master_enabled = true, time_mode = :mode, "
                "manual_time_local = :at, legacy_time_local = null, timezone_name = :zone, quiet_start = null, "
                "quiet_end = null, pause_until = null, revision = smart_reminder_preferences.revision + 1"),
                {"u": user_id, "mode": "manual_locked" if study_time else "auto",
                 "at": time.fromisoformat(study_time) if study_time else None, "zone": zone_name})
            if study_time is None:
                await session.execute(text(
                    "update course_miniapp_profiles set moment_state = null where user_id = :u"), {"u": user_id})
                # A repeated lesson gives no XP and lights no streak, so the first day needs a
                # lesson that is new again: the course starts over from its first part.
                await session.execute(text(
                    "update course_progress set completed_lessons_count = 0, current_lesson_id = null, "
                    "last_completed_lesson_id = null, last_completed_at = null where user_id = :u"), {"u": user_id})
                await session.execute(text(
                    "delete from course_miniapp_events where user_id = :u and event_name = 'lesson_completed'"),
                    {"u": user_id})
            if state != "empty":
                user = await session.get(User, user_id)
                done = await CourseMiniAppProfileService(session).complete_foundation(
                    user, foundation_id=COURSE_FOUNDATION_ID, foundation_version=COURSE_FOUNDATION_VERSION,
                    event_id=f"lab-presence-foundation-{telegram_id}", source="android_course")
                if not done["ok"]:
                    raise SystemExit(f"foundation: {done['error']}")
            await session.commit()
            return f"{telegram_id} is now '{state}' on {today} {zone_name}, study time {study_time or 'unknown'}"
    finally:
        await engine.dispose()


def presence(args: argparse.Namespace) -> None:
    _configure(args.database_url, args.signing_secret.read_text().strip())
    study_time = None if args.study_time == "none" else args.study_time
    print(asyncio.run(_presence(_lab_account(args.telegram_id), args.state, args.zone, study_time)))


FRIEND_STATES = ("friend-asks", "friend-full", "friend-ready")
QUESTS_STATES = ("new-day", "week-ready", "month-last", "yesterday", "full-reserve", *FRIEND_STATES)


async def _friend_week(session, user, friend, state: str, study) -> None:
    """The two are friends who studied this week; the offer and the answer go through the real service."""
    from datetime import datetime, timezone

    from sqlalchemy import delete

    from app.config import settings
    from app.db.models.course_friend_quest import CourseFriendQuest
    from app.db.models.course_friendship import CourseFriendship
    from app.services.course_friend_quest_service import FriendQuests

    settings.COURSE_QUESTS_ENABLED = settings.COURSE_FRIENDS_ENABLED = True
    low, high = sorted((user.id, friend.id))
    for model in (CourseFriendQuest, CourseFriendship):
        await session.execute(delete(model).where(model.user_low_id == low, model.user_high_id == high))
    now = datetime.now(timezone.utc)
    session.add(CourseFriendship(user_low_id=low, user_high_id=high, status="friends", requested_by_id=friend.id,
                                 requested_at=now, accepted_at=now, source="link"))
    study(user, "start", 10)
    study(friend, "start", 10)
    await session.flush()
    quests = FriendQuests(session, settings)
    ref = {user.id: friend, friend.id: user}

    async def act(who, action: str) -> None:
        people = await quests.friends.friend_cards(who.id, [ref[who.id].id])
        await quests.act(who, action, person_ref=people[ref[who.id].id]["person_ref"])

    await act(friend, "offer")
    if state == "friend-asks":
        return
    await act(user, "accept")
    study(user, "goal", 800)
    if state == "friend-ready":
        study(friend, "part", 40)


async def _quests(telegram_id: int, state: str, friend_id: int | None = None) -> str:
    from datetime import date, datetime, timedelta, timezone

    from sqlalchemy import delete, select

    from app.db.models.course_xp_event import CourseXpEvent
    from app.db.models.user import User
    from app.db.session import async_session_maker, engine
    from app.services import course_streak_freeze as freezes
    from app.services.course_gamification_service import CourseGamificationService
    from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
    from app.services.course_quests_service import (
        ALL, CHEST_TYPE, FIRST, MONTH_CHESTS, PANDA_PACE, WEEK_DAYS, XP, _keep, chest_ref)

    try:
        async with async_session_maker() as session:
            user = (await session.execute(select(User).where(User.telegram_id == telegram_id))).scalar_one()
            profile = await CourseMiniAppProfileService(session).get_or_create(user.id)
            today = CourseGamificationService._local_day(profile.timezone_offset_minutes, datetime.now(timezone.utc))
            monday = today - timedelta(days=today.weekday())

            def event(kind: str, ref: str, xp: int, day: date) -> CourseXpEvent:
                return CourseXpEvent(user_id=user.id, activity_type=kind, activity_ref=ref, xp=xp, activity_date=day,
                                     week_start=day - timedelta(days=day.weekday()))

            friend = (await session.execute(select(User).where(User.telegram_id == friend_id))).scalar_one() if friend_id else None
            # Every state starts without chests, so a command can be repeated.
            await session.execute(delete(CourseXpEvent).where(
                CourseXpEvent.user_id.in_([who.id for who in (user, friend) if who]),
                CourseXpEvent.activity_type.in_((CHEST_TYPE, "lab_quests")) | CourseXpEvent.activity_ref.like("lab-friend:%")))
            _keep(profile, {})
            profile.streak_freezes = freezes.FREEZE_MAX if state == "full-reserve" else 0
            if state == "new-day":
                # Today has no activity yet; its plan becomes yesterday's, so the next map builds a new one.
                await session.execute(delete(CourseXpEvent).where(
                    CourseXpEvent.user_id == user.id, CourseXpEvent.activity_date == today))
                head = str(profile.daily_plan_key or "").rpartition(":")[0]
                profile.daily_plan_key = f"{head}:{today - timedelta(days=1)}" if head else None
            elif state == "week-ready":
                goal = 7 * PANDA_PACE + WEEK_DAYS * CourseMiniAppProfileService.resolve_daily_goal_xp(profile)
                session.add(event("lab_quests", f"lab-quests:{monday}", goal, monday))
            elif state == "month-last":
                first = today.replace(day=1)
                days = [day for back in range(28) if (day := first + timedelta(days=back)) != today]
                refs = [chest_ref(day, chest) for day in days for chest in (FIRST, ALL)][:MONTH_CHESTS - 1]
                session.add_all(event(CHEST_TYPE, ref, XP[FIRST], first) for ref in refs)
            elif state == "yesterday":
                _keep(profile, {(today - timedelta(days=1)).isoformat(): [ALL]})
            elif state in FRIEND_STATES:
                def study(who, name: str, xp: int) -> None:
                    row = event("training", f"lab-friend:{name}:{monday}", xp, monday)
                    row.user_id = who.id
                    session.add(row)

                await CourseMiniAppProfileService(session).get_or_create(friend.id)
                await _friend_week(session, user, friend, state, study)
            await session.commit()
            return f"{telegram_id} is now '{state}' on {today}"
    finally:
        await engine.dispose()


def quests(args: argparse.Namespace) -> None:
    _configure(args.database_url, args.signing_secret.read_text().strip())
    if (args.state in FRIEND_STATES) != (args.friend_id is not None):
        raise SystemExit("--friend-id goes with the friend-* states")
    friend_id = None if args.friend_id is None else _lab_account(args.friend_id)
    print(asyncio.run(_quests(_lab_account(args.telegram_id), args.state, friend_id)))


async def _approve(telegram_id: int, full_name: str) -> str:
    from sqlalchemy import text

    from app.config import settings
    from app.db.session import async_session_maker
    from app.services.desktop_auth_service import DesktopAuthService

    async with async_session_maker() as session:
        row = (await session.execute(text(
            "select id from desktop_link_requests where status = 'pending' and platform = 'android' "
            "order by created_at desc limit 1"))).first()
        if row is None:
            return "no pending android link request"
        result = await DesktopAuthService(session, settings).approve_link_request(
            link_request_id=row[0], telegram_id=telegram_id)
        await session.execute(text("update users set full_name = :name where telegram_id = :id"),
                              {"name": full_name, "id": telegram_id})
        await session.commit()
        return f"approved {telegram_id}: {result}"


def approver(args: argparse.Namespace) -> None:
    _configure(args.database_url, args.signing_secret.read_text().strip())
    adb = [args.adb] + (["-s", args.serial] if args.serial else [])
    subprocess.run(adb + ["logcat", "-c"], check=True)
    stream = subprocess.Popen(adb + ["logcat", "-v", "brief", "-s", "HskLab:I"],
                              stdout=subprocess.PIPE, text=True)
    assert stream.stdout is not None

    async def follow() -> None:
        # One event loop for the whole run: the database engine's pool is bound to it.
        print("waiting for HskLab approve lines", flush=True)
        while line := await asyncio.to_thread(stream.stdout.readline):
            match = APPROVE_LINE.search(line.strip())
            if not match:
                continue
            telegram_id, name = int(match.group(1)), match.group(2).strip()
            if telegram_id not in LAB_ID_RANGE:
                print(f"refused non-lab id {telegram_id}", flush=True)
                continue
            # The app reserves the link a moment after the tap; give it time to arrive.
            for _ in range(10):
                outcome = await _approve(telegram_id, name)
                if not outcome.startswith("no pending"):
                    break
                await asyncio.sleep(1)
            print(outcome, flush=True)

    asyncio.run(follow())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database-url", default=os.environ.get("LAB_DATABASE_URL", ""),
                        help="postgresql+asyncpg URL of a scratch database on loopback")
    parser.add_argument("--signing-secret", type=Path, required=True,
                        help="file holding a stable DESKTOP_AUTH_SIGNING_SECRET (32+ chars)")
    commands = parser.add_subparsers(dest="command", required=True)
    serve_args = commands.add_parser("serve")
    serve_args.add_argument("--tls-dir", type=Path, required=True, help="holds server.pem and server.key")
    # The emulator reaches the host loopback as 10.0.2.2; nothing else needs it.
    serve_args.add_argument("--host", default="127.0.0.1")
    serve_args.add_argument("--port", type=int, default=8443)
    serve_args.add_argument("--adaptive", action="store_true", help="turn on the in-lesson personal review")
    serve_args.add_argument("--hold-file", type=Path, help="hold requests whose path starts with a line of it")
    approver_args = commands.add_parser("approver")
    approver_args.add_argument("--adb", default=str(Path.home() / "Library/Android/sdk/platform-tools/adb"))
    approver_args.add_argument("--serial", default=os.environ.get("ANDROID_SERIAL"))
    seed_args = commands.add_parser("seed-mistakes")
    seed_args.add_argument("--telegram-id", type=int, required=True)
    seed_args.add_argument("--level", default="hsk1")
    seed_args.add_argument("--lesson", type=int, default=1)
    seed_args.add_argument("--count", type=int, default=8)
    presence_args = commands.add_parser("presence")
    presence_args.add_argument("--telegram-id", type=int, required=True)
    presence_args.add_argument("--state", choices=sorted(PRESENCE_STATES), required=True)
    presence_args.add_argument("--zone", required=True, help="the emulator's time zone, e.g. Asia/Tashkent")
    presence_args.add_argument("--study-time", default="19:00", help="personal study time, HH:MM, or none")
    quests_args = commands.add_parser("quests")
    quests_args.add_argument("--telegram-id", type=int, required=True)
    quests_args.add_argument("--state", choices=QUESTS_STATES, required=True)
    quests_args.add_argument("--friend-id", type=int, help="the second lab account, for the friend-* states")
    args = parser.parse_args()
    if not args.database_url:
        parser.error("--database-url or LAB_DATABASE_URL is required")
    {"serve": serve, "approver": approver, "seed-mistakes": seed_mistakes,
     "presence": presence, "quests": quests}[args.command](args)


if __name__ == "__main__":
    main()
