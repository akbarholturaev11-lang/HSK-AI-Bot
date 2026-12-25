"""«Bugungi reja» — signal, ruxsat va muzlatilgan rejani birlashtiruvchi qatlam.

Bu yerda I/O bor (shuning uchun `DailyPlanService` sof bo'lib qoladi) va
aynan uchta ish qilinadi:

1. `LearningSignalsService` orqali signallarni o'qish;
2. ruxsat ko'rinishini MAVJUD gating servislaridan yig'ish — bu yerda hech
   qanday yangi limit qoidasi YOZILMAYDI, aks holda "Known Problem 3"
   (bir xil bo'limga ikki xil qoida) takrorlanardi;
3. kunlik rejani kaliti bo'yicha olish yoki bir marta qurib muzlatish.

Natija `/api/v3/map` va native klientlarning map javobiga bir xil shaklda
qo'shiladi, ya'ni Android va Desktop uni kod o'zgartirmasdan oladi.
"""

from __future__ import annotations

import json
import logging

from app.services.course_miniapp_access_service import (
    CourseMiniAppAccessService,
)
from app.services.daily_plan_service import (
    ACCESS_LOCKED,
    ACCESS_OPEN,
    DailyPlanService,
    plan_key,
)
from app.services.learning_signals import LearningSignalsService
from app.services.voice_practice_service import VoicePracticeService
from app.services.entitlements.lesson_access import LessonAccessService


logger = logging.getLogger(__name__)

# Test markazi va mashq drilllari ayni bepul slotni bo'lishadi
# (`CourseHskExamService.HSK_EXAM_ACCESS_FEATURE == "training_test"`).
PRACTICE_FEATURE = "training_test"


class CourseTodayService:
    def __init__(self, session):
        self.session = session
        self.access = CourseMiniAppAccessService(session)
        self.signals = LearningSignalsService(session)
        # Known once the plan is built: a free practice is left today.
        self.practice_open: bool | None = None

    async def _access_view(self, user, *, level, current_part, is_paid, access_policy) -> dict:
        """Har vazifa hozir ochiqmi: open / ad / locked.

        Qiymatlar MAVJUD servislardan o'qiladi — bu yerda yangi qoida yo'q.
        """
        view = {}

        # Dars: admin siyosati (obuna / reklama / vaqtincha bepul).
        lesson = await LessonAccessService(self.session).status(
            user, level=level, lesson_order=current_part,
        )
        view["lesson"] = ACCESS_OPEN if lesson["allowed"] else ACCESS_LOCKED
        # Training tests and mistake review share the same entitlement action.
        # Reading it twice would repeat policy/usage DB checks on every map load.
        practice_status = await self.access.daily_status(user, PRACTICE_FEATURE)
        self.practice_open = bool(practice_status.get("allowed"))
        practice_access = ACCESS_OPEN if self.practice_open else ACCESS_LOCKED
        view[PRACTICE_FEATURE] = practice_access
        view["mistake_review"] = practice_access

        # Voice: reklama yo'li YO'Q — bepul limit tugasa faqat obuna.
        try:
            remaining = await VoicePracticeService(self.session).remaining_free_sessions(user)
        except Exception:  # noqa: BLE001 — reja voice tufayli yiqilmasin
            logger.exception("Voice access probe failed for user %s", getattr(user, "id", None))
            remaining = 0
        view["voice"] = ACCESS_OPEN if (remaining is None or remaining > 0) else ACCESS_LOCKED
        return view

    @staticmethod
    def _stored_tasks(profile, key: str) -> list[dict] | None:
        if str(getattr(profile, "daily_plan_key", "") or "") != key:
            return None
        raw = getattr(profile, "daily_plan_json", None)
        if not raw:
            return None
        try:
            tasks = json.loads(raw)
        except (TypeError, ValueError):
            return None
        return tasks if isinstance(tasks, list) else None

    @staticmethod
    def _previous_tasks(profile, local_day: str) -> list[dict]:
        """Oldingi KUNGI reja. Shu kunning o'zida qayta qurilsa — bo'sh."""
        key = str(getattr(profile, "daily_plan_key", "") or "")
        if not key or key.rpartition(":")[2] == local_day:
            return []
        try:
            tasks = json.loads(getattr(profile, "daily_plan_json", None) or "[]")
        except (TypeError, ValueError):
            return []
        return [task for task in tasks if isinstance(task, dict)] if isinstance(tasks, list) else []

    async def payload(
        self,
        user,
        *,
        profile,
        progress,
        level: str,
        is_paid: bool,
        access_policy,
    ) -> dict | None:
        """Map javobiga qo'shiladigan `today` bloki. Xato bo'lsa None."""
        try:
            signals = await self.signals.load(
                user, profile=profile, progress=progress, level=level
            )
            access = await self._access_view(
                user,
                level=level,
                current_part=signals.current_part,
                is_paid=is_paid,
                access_policy=access_policy,
            )
            key = plan_key(level=level, local_day=signals.local_day)
            tasks = self._stored_tasks(profile, key)
            if tasks is None:
                # Kuniga ATIGI bir marta: shundan keyin task identity'si
                # muzlaydi va kun davomida o'zgarmaydi.
                seed = f"{getattr(user, 'id', 0)}|{signals.local_day}"
                tasks = DailyPlanService.build(
                    signals, access=access, seed=seed,
                    previous=self._previous_tasks(profile, signals.local_day),
                )
                profile.daily_plan_key = key
                profile.daily_plan_json = json.dumps(tasks, ensure_ascii=False)
            view = DailyPlanService.hydrate(tasks, signals, access=access)
            view["level"] = level
            view["local_day"] = signals.local_day
            return view
        except Exception:  # noqa: BLE001 — reja map javobini yiqitmasin
            logger.exception("Daily plan build failed for user %s", getattr(user, "id", None))
            return None
