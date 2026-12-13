"""Server-side realtime Android push triggers (release only).

D38: the legacy study wake is gone; Smart owns study reminders, and older
APKs keep their local WorkManager reminder.

The server only wakes the device. Android still verifies release/course/account
state before showing a notification, and WorkManager remains the fallback.
"""

from __future__ import annotations

import logging

from sqlalchemy import select

from app.config import settings
from app.db.models.android_push import AndroidPushToken
from app.db.models.desktop import DesktopDevice
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.android_push_service import AndroidPushService, AndroidPushTarget
from app.services.android_release_service import AndroidReleaseService


logger = logging.getLogger(__name__)
LAST_UPDATE_PUSH_VERSION_KEY = "android_last_update_push_version"
class AndroidRealtimePushService:
    def __init__(self, session, settings_obj=settings):
        self.session = session
        self.settings = settings_obj
        self.push = AndroidPushService(session, settings_obj)

    async def send_release_if_needed(self) -> int:
        if not bool(getattr(self.settings, "ANDROID_PUSH_UPDATES_ENABLED", False)):
            return 0
        if not self.push.configured:
            return 0

        release = await AndroidReleaseService(self.session).serve()
        if (
            release is None
            or release.version_code is None
            or not release.can_self_update
        ):
            return 0

        repo = BotSettingRepository(self.session)
        raw = await repo.get(LAST_UPDATE_PUSH_VERSION_KEY)
        try:
            last_version = int(raw or 0)
        except (TypeError, ValueError):
            last_version = 0
        if release.version_code <= last_version:
            return 0

        rows = (
            await self.session.execute(
                select(AndroidPushToken.token, AndroidPushToken.device_id)
                .join(DesktopDevice, AndroidPushToken.device_id == DesktopDevice.id)
                .where(
                    DesktopDevice.platform == "android",
                    DesktopDevice.revoked_at.is_(None),
                )
            )
        ).all()
        if not rows:
            return 0

        targets = [
            AndroidPushTarget(
                token=token,
                device_id=device_id,
                data={
                    "kind": "app_update",
                    "version_code": release.version_code,
                },
            )
            for token, device_id in rows
        ]
        results = await self.push.send_batch(targets, ttl_seconds=86400)
        accepted = sum(1 for result in results if result.accepted)
        transient_failure = any(
            not result.accepted and not result.stale_token
            for result in results
        )

        # Client-side UpdateNotices has its own per-version dedupe, so retrying
        # after a partial transport failure cannot show duplicate notices.
        if not transient_failure:
            await repo.set(LAST_UPDATE_PUSH_VERSION_KEY, str(release.version_code))
            await self.session.commit()
        return accepted
