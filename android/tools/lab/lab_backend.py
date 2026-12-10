"""Local backend for the Android lab tests and measurements (NXT-001 3.2-3.7).

Three commands, all run from the repository root with the project virtualenv:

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
    args = parser.parse_args()
    if not args.database_url:
        parser.error("--database-url or LAB_DATABASE_URL is required")
    {"serve": serve, "approver": approver, "seed-mistakes": seed_mistakes}[args.command](args)


if __name__ == "__main__":
    main()
