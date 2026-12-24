"""Bearer-authenticated feature adapters for the native Android client.

The Telegram Mini App already owns the canonical implementation for practice,
mistakes, gamification, referral and voice practice. Android has no Telegram
``initData`` inside the native app, so this module only resolves the user from
the shared native access token and delegates to those same services.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import time
from html import escape
from aiogram.types import BufferedInputFile
from app.services.admin_notify_service import AdminNotifyService
from app.services.admin_pwa_native_reports import (
    NativeReportRateLimited, finish_native_report, reserve_native_report,
)
from typing import Annotated, Any, Callable, Literal, TypeVar

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from app.api.miniapp_practice import MASTERY_FEATURES
from app.api.desktop_practice import (
    DesktopPracticeCompleteRequest,
    DesktopPracticeError,
    DesktopPracticeStartRequest,
    MAX_DESKTOP_PRACTICE_COMPLETE_BODY_BYTES,
    _validate_selection as _validate_practice_selection,
    _validated_payload as _validated_practice_payload,
)
from app.api.desktop_rating import (
    MAX_LEADERBOARD_ITEMS,
    challenge_ref,
    _public_payload as _public_rating_payload,
)
from app.api.desktop_referral import (
    MAX_REFERRAL_ITEMS,
    _public_item as _public_referral_item,
)
from app.api.desktop_subscription import (
    DesktopSubscriptionEventRequest,
    DesktopSubscriptionQuoteRequest,
    DesktopSubscriptionSubmitRequest,
    MAX_DESKTOP_SUBSCRIPTION_SUBMIT_BODY_BYTES,
    _validated_payload as _validated_checkout_payload,
    _validate_receipt_data_url,
)
from app.api.desktop_voice import (
    DesktopSessionId,
    DesktopVoiceEndRequest,
    DesktopVoicePronounceRequest,
    DesktopVoiceStartRequest,
    MAX_DESKTOP_VOICE_AUDIO_BODY_BYTES,
    _decode_audio_data_url,
    _validated_payload as _validated_voice_payload,
)
from app.repositories.user_repo import UserRepository
from app.services.account_identity import actual_telegram_id
from app.services.assistant_assessment_service import assessment_started, assessment_finished, assessment_abandoned
from app.services.course_challenge_service import CourseChallengeService
from app.services.course_drill_signal_service import CourseDrillSignalService
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_word_mastery_service import CourseWordMasteryService
from app.services.course_hsk_exam_service import CourseHskExamService
from app.services.course_access_policy_service import CourseAccessPolicyService
from app.services.course_miniapp_access_service import CourseMiniAppAccessService
from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_miniapp_practice_service import CourseMiniAppPracticeService
from app.services.course_mistake_service import CourseMistakeService
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.desktop_subscription_service import DesktopSubscriptionError, DesktopSubscriptionService
from app.services.entitlements.state import has_full_access, resolve_state
from app.services.miniapp_hint_service import MiniAppHintService
from app.services import mistake_drill_factory as drills
from app.services.ad_placement_service import (
    AD_PLACEMENTS,
    AUDIENCE_FREE_ONLY,
    AdPlacementService,
    normalize_placement as normalize_ad_placement,
)
from app.services.entitlements.gate_shadow import shadow_compare_gate

ANDROID_SHADOW_TIMEOUT_SECONDS = 0.25
from app.services.pro_trial_service import ProTrialService, REASON_NOT_APPLICABLE
from app.services import learner_zone
from app.services.trial_risk_service import TrialRiskService
from app.services.referral_service import (
    REFERRAL_TRIAL_REQUIRED_ACTIVE,
    ReferralService,
    public_apps_url,
)
from app.services.study_miniapp_service import StudyMiniAppService
from app.services.subscription_entry_analytics_service import (
    SubscriptionEntryAnalyticsService,
)
from app.services.subscription_currency_service import SubscriptionCurrencyService
from app.services.user_access_state_service import UserAccessState, UserAccessStateService
from app.services.android_live_voice_service import live_voice_available
from app.services.voice_practice_service import (
    LANGUAGE_NAMES,
    MAX_TEXT_CHARS as VOICE_MAX_TEXT_CHARS,
    ROLE_PROMPTS,
    VoicePracticeError,
    VoicePracticeService,
)


logger = logging.getLogger(__name__)

PayloadModel = TypeVar("PayloadModel", bound=BaseModel)
MIN_TIMEZONE_OFFSET = -720
MAX_TIMEZONE_OFFSET = 840
MAX_ANDROID_JSON_BODY_BYTES = 16 * 1024
MAX_ANDROID_BUG_REPORT_BODY_BYTES = 800 * 1024
MAX_ANDROID_BUG_REPORT_IMAGE_BYTES = 550 * 1024
ANDROID_PROFILE_AVATARS = {"", "panda_cheer", "panda_streak", "panda_worried"}

ANDROID_CHECKOUT_ORIGIN_SOURCES = {
    "onboarding_plan": "android_onboarding_plan",
    "hsk30_onboarding": "android_hsk30_onboarding",
    "hsk30_content": "android_hsk30_onboarding",
    "hsk30_settings": "android_hsk30_settings",
    "course_expired": "android_course_expired",
    "course_limit": "android_course_limit",
    "course_lesson_limit": "android_course_lesson_limit",
    "practice_limit": "android_practice_limit",
    "practice_placement": "android_practice_placement",
    "practice_mock": "android_practice_mock",
    "practice_mistakes": "android_practice_mistakes",
    "recognition_limit": "android_recognition_limit",
    "pronunciation_limit": "android_pronunciation_limit",
    "voice_limit": "android_voice_limit",
    "profile_subscription": "android_profile_subscription",
    "profile_renewal": "android_profile_renewal",
}

# Reklama turlaridan Android nimani ko'rsatishi mumkin.
#
# `app` turi HECH QAYSI kanalda berilmaydi: u desktop ilovani yuklab olishga
# chaqiradigan promo, telefonda ma'nosi yo'q va platforma tugmalari Mini App
# maketiga qurilgan.
#
# `dars_yakuni` turi ostida OBUNA tugmasi bilan chiqadi, shuning uchun u faqat
# `direct` kanalda (APK / sayt / Telegram). Google Play build'i ilova ichida
# tashqi to'lovga chaqira olmaydi.
ANDROID_AD_TYPES_BY_CHANNEL = {
    "play": ("odiy", "hamkorlik", "bot"),
    "direct": ("odiy", "hamkorlik", "bot", "dars_yakuni"),
}
# Noma'lum qiymat kelsa cheklangan to'plam ishlaydi — xato tomonga emas.
ANDROID_DEFAULT_AD_CHANNEL = "play"

AndroidSessionId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=8, max_length=120),
]
AndroidQuestionId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=160),
]


class AndroidFeatureError(RuntimeError):
    def __init__(self, code: str, *, status_code: int):
        super().__init__(code)
        self.code = code
        self.status_code = status_code




class AndroidProfileUpdateRequest(BaseModel):
    """Editable app-profile fields; Telegram identity itself stays read-only."""

    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(default="", max_length=80)
    avatar_key: str = Field(default="", max_length=32)


class AndroidBugReportRequest(BaseModel):
    """Android issue report; screenshot is included only with user consent."""

    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=5, max_length=2000)
    screenshot_data_url: str = Field(default="", max_length=750_000)
    app_version: str = Field(default="", max_length=40)
    screen: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def validate_description(self):
        self.description = self.description.strip()
        if len(self.description) < 5:
            raise ValueError("description too short")
        return self


def _bug_report_image(data_url: str) -> bytes | None:
    if not data_url:
        return None
    prefix = "data:image/jpeg;base64,"
    if not data_url.startswith(prefix):
        raise AndroidFeatureError("android_request_invalid", status_code=422)
    try:
        raw = base64.b64decode(data_url[len(prefix):], validate=True)
    except (ValueError, binascii.Error) as exc:
        raise AndroidFeatureError("android_request_invalid", status_code=422) from exc
    if not raw.startswith(b"\xff\xd8\xff") or len(raw) > MAX_ANDROID_BUG_REPORT_IMAGE_BYTES:
        raise AndroidFeatureError("android_request_invalid", status_code=422)
    return raw


class AndroidActivityFeedbackContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["lesson", "foundation", "practice", "voice"]
    level: Literal["hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"]
    lesson_id: int | None = Field(default=None, ge=1, le=500)


class AndroidActivityFeedbackPrepare(BaseModel):
    model_config = ConfigDict(extra="forbid")
    context: AndroidActivityFeedbackContext
    presentation: Literal["bot"] = "bot"


class AndroidActivityFeedbackSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    feedback_id: int = Field(gt=0, le=2147483647)
    liked_code: str | None = Field(default=None, max_length=64)
    liked_sub_code: str | None = Field(default=None, max_length=64)
    liked_other_text: str | None = Field(default=None, max_length=1000)
    disliked_code: str | None = Field(default=None, max_length=64)
    disliked_detail_text: str | None = Field(default=None, max_length=1000)
    paid_code: str | None = Field(default=None, max_length=64)
    paid_sub_code: str | None = Field(default=None, max_length=64)
    paid_other_text: str | None = Field(default=None, max_length=1000)
    # Native always uses the canonical full question flow.
    context: None = None
    answer: None = None
    comment: None = None


class AndroidVoiceStartRequest(DesktopVoiceStartRequest):
    """Android can opt into Live only when the server advertises the pilot."""

    mode: Literal["turn", "live"] = "turn"


class AndroidAdViewRequest(BaseModel):
    """Reports a watched ad.

    `access_ref` va `attempt_token` OLIB TASHLANDI: ular reklama ko'rib kirish
    ochish uchun edi. Endi reklama hech narsani ochmaydi, shuning uchun
    ko'rsatish faqat kunlik chegara uchun hisoblanadi.

    Eski klientlar bu maydonlarni hali yuborishi mumkin, shuning uchun model
    `extra="ignore"` bilan ishlaydi — aks holda eski build 422 olardi.
    """

    model_config = ConfigDict(extra="ignore")

    ad_id: int = Field(ge=1)
    watched_seconds: int = Field(default=0, ge=0, le=3600)
    feature: str = Field(default="", max_length=40)
    lesson_order: int = Field(default=0, ge=0, le=10_000)
    placement: str = Field(default="screen_center", max_length=24)


class AndroidVoiceMessageRequest(BaseModel):
    """One turn of a conversation: spoken or typed.

    The Mini App's call screen has a keyboard next to the microphone — a
    learner on a bus, or one whose microphone is refused, still gets to answer.
    The service has always accepted typed text; only this adapter insisted on
    audio, so the Android client had no way to offer the keyboard.

    Exactly one of the two is expected. Both would leave it ambiguous which one
    the turn should be graded on.
    """

    model_config = ConfigDict(extra="forbid")

    session_id: DesktopSessionId
    audio_data_url: str = Field(default="", max_length=MAX_DESKTOP_VOICE_AUDIO_BODY_BYTES)
    text: str = Field(default="", max_length=VOICE_MAX_TEXT_CHARS)

    @model_validator(mode="after")
    def _exactly_one_input(self) -> "AndroidVoiceMessageRequest":
        spoken = bool(self.audio_data_url.strip())
        typed = bool(self.text.strip())
        if spoken == typed:
            raise ValueError("audio_data_url yoki text — bittasi kerak")
        return self


class AndroidDrillWordsRequest(BaseModel):
    """Which words to drill next — the server chooses, the client shows them.

    The answer carries the character and whether it is a review or a new word,
    nothing else: the visible text stays on the client, so switching language
    never changes what is being asked.
    """

    model_config = ConfigDict(extra="forbid")

    feature: Literal["recognition", "pronunciation"]
    limit: int = Field(default=10, ge=1, le=30)


class AndroidChallengeCreateRequest(BaseModel):
    """Challenge another learner to the same short quiz.

    The Mini App offers this from the leaderboard; Android could see the
    league but never take part in it.
    """

    model_config = ConfigDict(extra="forbid")

    opponent_ref: str = Field(min_length=8, max_length=64)
    level: str = Field(default="", max_length=16)
    language: str = Field(default="", max_length=8)


class AndroidChallengeRespondRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["accept", "decline"]


class AndroidChallengeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1, max_length=80)
    selected_index: int = Field(ge=0, le=32)


class AndroidChallengeSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[AndroidChallengeAnswer] = Field(default_factory=list, max_length=40)
    duration_seconds: int = Field(default=0, ge=0, le=7200)


class AndroidHintDismissRequest(BaseModel):
    """Yopilgan blokchaning kaliti.

    Kalitdan boshqa hech nima yuborilmaydi: yozuv kuni serverda quriladi.
    """

    model_config = ConfigDict(extra="forbid")

    hint: str = Field(min_length=1, max_length=48)


class AndroidSubscriptionCurrencyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: Literal["TJS", "UZS", "RUB", "CNY", "USD"]


class AndroidDrillGateRequest(BaseModel):
    """May this learner open the drill right now?

    The rule is the Mini App's, not a second one: a free learner gets the
    section once (`lifetime`), and an admin "free until" period opens it for
    everyone. The count is kept by the server, so the client cannot talk its
    way in.
    """

    model_config = ConfigDict(extra="forbid")

    feature: Literal["recognition", "pronunciation"]
    ref: str = Field(default="", max_length=48)
    #: E'TIBORGA OLINMAYDI. Reklama ko'rib bo'limni ochish olib tashlandi,
    #: lekin do'kondagi eski build hali bu maydonni yuboradi va model
    #: `extra="forbid"` — maydon olib tashlansa o'sha build 422 oladi.
    access_ref: str = Field(default="", max_length=160)


class AndroidDrillMistakeEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hanzi: str = Field(min_length=1, max_length=16)
    selected: str = Field(default="", max_length=64)


class AndroidDrillResultEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hanzi: str = Field(min_length=1, max_length=16)
    correct: bool = False


class AndroidDrillReportRequest(BaseModel):
    """What happened in a client-built drill.

    Only the character the learner got wrong is reported; the question and the
    right answer are rebuilt from the server's own dictionary, so a forged
    mistake cannot be written.
    """

    model_config = ConfigDict(extra="forbid")

    feature: Literal["recognition", "memorize", "pronunciation"]
    level: str = Field(default="", max_length=16)
    language: str = Field(default="", max_length=8)
    mistakes: list[AndroidDrillMistakeEntry] = Field(default_factory=list, max_length=50)
    results: list[AndroidDrillResultEntry] = Field(default_factory=list, max_length=50)


class AndroidExamStartRequest(BaseModel):
    """Opens one HSK exam — the same exam the Mini App's test centre opens."""

    model_config = ConfigDict(extra="forbid")

    level: str = Field(min_length=1, max_length=16)
    language: str = Field(default="", max_length=8)
    access_ref: str = Field(default="", max_length=160)
    ad_supported: bool = False


class AndroidExamAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: AndroidQuestionId
    selected_index: int = Field(ge=0, le=32)


class AndroidExamCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: AndroidSessionId
    level: str = Field(default="", max_length=16)
    language: str = Field(default="", max_length=8)
    answers: list[AndroidExamAnswer] = Field(default_factory=list)


class AndroidMistakeReviewStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ad_supported: bool = False
    access_ref: str = Field(default="", max_length=160)
    # Universal takror (v3): kategoriya doirasi va ilova ko'rsata oladigan
    # mashq turlari. `formats` yo'q — eski build, faqat variantli savollar.
    category: str | None = Field(default=None, max_length=24)
    formats: list[Annotated[str, StringConstraints(max_length=40)]] | None = Field(
        default=None, max_length=40
    )
    language: str | None = Field(default=None, max_length=8)
    # NXT-001 3.7: the review grades on the device; each question carries its key.
    local_grading: bool = False


class AndroidMistakeReviewAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: AndroidSessionId
    question_id: AndroidQuestionId
    selected_index: int | None = Field(default=None, ge=0, le=32)
    # Gap tuzish savoli: tanlangan bo'laklar tartibi.
    selected_tokens: list[Annotated[str, StringConstraints(max_length=200)]] | None = Field(
        default=None, max_length=30
    )
    # NXT-001 3.7: the device's verdict, never trusted; a mismatch is logged.
    local_correct: bool | None = None

    @model_validator(mode="after")
    def _one_answer(self):
        if (self.selected_index is None) == (self.selected_tokens is None):
            raise ValueError("exactly one of selected_index / selected_tokens is required")
        return self


class AndroidMistakeReviewCompleteAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: AndroidQuestionId
    # v3 javoblarni serverdagi yozuvdan oladi; bo'lak javobida indeks yo'q.
    selected_index: int | None = Field(default=None, ge=0, le=32)


class AndroidMistakeReviewCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: AndroidSessionId
    answers: list[AndroidMistakeReviewCompleteAnswer] = Field(default_factory=list)


def _access_token(request: Request) -> str:
    value = str(request.headers.get("Authorization", "") or "")
    scheme, separator, token = value.partition(" ")
    if separator and scheme.lower() == "bearer":
        return token.strip()
    return ""


async def _validated_payload(
    request: Request,
    model_type: type[PayloadModel],
    *,
    max_body_bytes: int = MAX_ANDROID_JSON_BODY_BYTES,
) -> PayloadModel:
    content_type = str(request.headers.get("Content-Type", "") or "")
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise AndroidFeatureError("android_request_invalid", status_code=415)

    content_length = str(request.headers.get("Content-Length", "") or "").strip()
    if content_length:
        try:
            parsed_length = int(content_length)
        except ValueError as exc:
            raise AndroidFeatureError("android_request_invalid", status_code=400) from exc
        if parsed_length < 0 or parsed_length > max_body_bytes:
            raise AndroidFeatureError("android_request_too_large", status_code=413)

    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > max_body_bytes:
            raise AndroidFeatureError("android_request_too_large", status_code=413)
    try:
        return model_type.model_validate_json(bytes(body))
    except (ValidationError, ValueError, TypeError) as exc:
        raise AndroidFeatureError("android_request_invalid", status_code=422) from exc


def _timezone_offset(request: Request) -> int | None:
    raw = request.query_params.get("tz")
    if raw is None:
        return None
    try:
        offset = int(raw)
    except (TypeError, ValueError) as exc:
        raise AndroidFeatureError("android_request_invalid", status_code=422) from exc
    if offset < MIN_TIMEZONE_OFFSET or offset > MAX_TIMEZONE_OFFSET:
        raise AndroidFeatureError("android_request_invalid", status_code=422)
    return offset


def _error_response(
    error: AndroidFeatureError | DesktopAuthError | DesktopPracticeError | VoicePracticeError | DesktopSubscriptionError,
) -> JSONResponse:
    return JSONResponse(
        status_code=getattr(error, "status_code", 400),
        content={"ok": False, "error": getattr(error, "code", "android_unavailable")},
        headers={"Cache-Control": "no-store"},
    )


def _service_response(result: dict[str, Any]) -> JSONResponse:
    if result.get("ok") is True:
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
    code = str(result.get("error") or "android_unavailable")
    status = (
        403
        if code
        in {
            "free_feature_limit_reached",
            "access_start_first",
            "ad_authorization_required",
            "invalid_ad_authorization",
            "course_access_blocked",
        }
        else 404
        if code in {"mistake_review_empty"}
        else 409
    )
    content: dict[str, Any] = {"ok": False, "error": code}
    if "ad" in result:
        content["ad"] = result["ad"]
    # Kunlik limit qachon ochilishi (UTC ISO) va u umuman ochiladimi. Klient
    # buni o'z vaqt mintaqasida ko'rsatadi; server formatlangan soat bermaydi.
    for key in ("reset_at", "lifetime"):
        if key in result:
            content[key] = result[key]
    return JSONResponse(
        status_code=status,
        content=content,
        headers={"Cache-Control": "no-store"},
    )


def _public_android_referral_item(entry: dict[str, Any], *, secret: str) -> dict[str, Any]:
    """Mini App referral row without exposing Telegram or database ids."""

    row = _public_referral_item(entry)
    row.update(
        {
            "rank": int(entry.get("rank") or 0),
            "username": str(entry.get("username") or "").strip().lstrip("@")[:32],
            "xp": int(entry.get("xp") or entry.get("league_points") or 0),
            "total_xp": int(entry.get("total_xp") or 0),
            "challenge_ref": challenge_ref(entry.get("telegram_id"), secret, user_id=entry.get("user_id")),
        }
    )
    return row


def _bot_url(settings_obj) -> str:
    """Deep link to the bot chat where the subscription Mini App is offered."""

    username = str(getattr(settings_obj, "BOT_USERNAME", "") or "").strip().lstrip("@")
    return f"https://t.me/{username}" if username else ""


async def _localize_android_checkout_prices(
    session,
    result: dict[str, Any],
    *,
    currency: str,
) -> dict[str, Any]:
    """Attach display prices without changing canonical or payment amounts."""

    prices = result.get("prices")
    if not isinstance(prices, dict) or not prices:
        return result

    rows_by_source: dict[str, list[tuple[dict[str, Any], int, int]]] = {}
    needs_conversion = False
    for method_prices in prices.values():
        if not isinstance(method_prices, dict):
            continue
        for price in method_prices.values():
            if not isinstance(price, dict):
                continue
            try:
                base_amount = int(price.get("base_amount") or 0)
                final_amount = int(price.get("final_amount") or 0)
            except (TypeError, ValueError):
                continue
            source_currency = str(price.get("currency") or "TJS")
            rows_by_source.setdefault(source_currency, []).append(
                (price, base_amount, final_amount)
            )
            needs_conversion = needs_conversion or (
                SubscriptionCurrencyService.normalize_display_currency(source_currency)
                != SubscriptionCurrencyService.normalize_display_currency(currency)
            )

    if not rows_by_source:
        return result

    currency_service = SubscriptionCurrencyService(session)
    rates = await currency_service.effective_rates() if needs_conversion else None
    for source_currency, rows in rows_by_source.items():
        amounts = [amount for _price, base, final in rows for amount in (base, final)]
        quotes = await currency_service.quote_display_amounts(
            amounts,
            currency,
            source_currency=source_currency,
            preloaded_rates=rates,
        )
        quote_iter = iter(quotes)
        for price, _base_amount, _final_amount in rows:
            base_amount, display_currency = next(quote_iter)
            final_amount, _ = next(quote_iter)
            price["display_base_amount"] = base_amount
            price["display_final_amount"] = final_amount
            price["display_currency"] = display_currency

    return result


def _subscription_payload(user, profile_payload: dict[str, Any], settings_obj) -> dict[str, Any]:
    """
    Legacy read-only subscription status for both flavors and older clients.
    The direct APK uses /subscription/checkout/* for manual receipt checkout;
    the Play flavor still has no actionable manual payment screen.
    """

    state = UserAccessStateService.classify(user)
    subscription = profile_payload.get("subscription") if isinstance(profile_payload, dict) else {}
    bot_url = _bot_url(settings_obj)
    return {
        "ok": True,
        "source": "android_subscription",
        "mode": "subscription",
        "access": {
            "state": state,
            "is_paid": state == UserAccessState.PAID,
            "expires_at": subscription.get("until") if isinstance(subscription, dict) else None,
        },
        "checkout_allowed": False,
        "read_only_reason": "android_checkout_is_in_telegram",
        "billing": {
            "provider": "telegram_bot",
            "configured": bool(bot_url),
            "bot_url": bot_url,
            "required_external_config": [] if bot_url else ["BOT_USERNAME"],
        },
    }


def create_android_features_router(
    *,
    session_factory,
    settings_obj,
    bot=None,
    practice_service_factory: Callable[..., CourseMiniAppPracticeService] = CourseMiniAppPracticeService,
    mistake_service_factory: Callable[..., CourseMistakeService] = CourseMistakeService,
    voice_service_factory: Callable[..., VoicePracticeService] = VoicePracticeService,
    gamification_service_factory: Callable[..., CourseGamificationService] = CourseGamificationService,
    exam_service_factory: Callable[..., CourseHskExamService] = CourseHskExamService,
    referral_service_factory: Callable[..., ReferralService] = ReferralService,
    challenge_service_factory: Callable[..., CourseChallengeService] = (
        CourseChallengeService
    ),
    mastery_service_factory: Callable[..., CourseWordMasteryService] = (
        CourseWordMasteryService
    ),
    drill_service_factory: Callable[..., CourseDrillSignalService] = (
        CourseDrillSignalService
    ),
) -> APIRouter:
    router = APIRouter(tags=["android-features"])
    # Per-process short throttle; distributed deployment additionally needs a
    # central rate limiter. This prevents common accidental repeat submits.
    bug_report_last_sent: dict[int, float] = {}

    async def _context(session, request: Request):
        return await DesktopAuthService(session, settings_obj).authenticate(
            _access_token(request)
        )

    async def _user(session, request: Request):
        context = await _context(session, request)
        telegram_id = actual_telegram_id(context.user)
        user = (await UserRepository(session).get_by_telegram_id(telegram_id)
                if telegram_id is not None else context.user)
        if not user:
            raise AndroidFeatureError("android_user_not_found", status_code=404)
        return user

    async def _actor(session, request: Request):
        context = await _context(session, request)
        # Keep the established Telegram service contract. Only accounts that
        # lack that real identity need the canonical authenticated User actor.
        telegram_id = actual_telegram_id(context.user)
        return telegram_id if telegram_id is not None else context.user

    async def _telegram_id(session, request: Request) -> int:
        telegram_id = actual_telegram_id(await _actor(session, request))
        if telegram_id is None:
            raise AndroidFeatureError("telegram_account_required", status_code=409)
        return telegram_id

    async def _optional_user(session, request: Request):
        context = await _context(session, request)
        telegram_id = actual_telegram_id(context.user)
        return (await UserRepository(session).get_by_telegram_id(telegram_id)
                if telegram_id is not None else context.user)

    def _ad_channel(request: Request) -> str:
        raw = str(request.query_params.get("channel") or "").strip().lower()
        return raw if raw in ANDROID_AD_TYPES_BY_CHANNEL else ANDROID_DEFAULT_AD_CHANNEL

    @router.get("/api/v3/android/ad")
    async def android_ad(request: Request):
        """Shu joyda ko'rsatilishi mumkin bo'lgan reklamalar.

        Joylar Mini App'nikining o'zi va faqat ikkitasi: dars yakuni va ekran
        markazi. Mashq sessiyalaridagi reklama OLIB TASHLANDI, va u bilan
        birga "reklama ko'rib bo'limni ochish" ham.

        Do'kondagi eski build hali `slot=practice` so'raydi. Unga 404
        beriladi: o'sha build 404 ni "reklama yo'q" deb o'qiydi va obuna
        yo'liga o'tadi — ya'ni eski ilova ham xato ko'rsatmasdan ishlaydi.

        Bitta reklama emas, RO'YXAT qaytariladi va kanal filtri ro'yxatga
        qo'llanadi. Sababi aniq: serverda bitta reklama tanlanib, keyin kanal
        filtri unga tushsa, `play` build'i `dars_yakuni` tanlangan kunlarda
        oddiy reklamalar bor bo'la turib reklamasiz qolardi.

        Til hisobdan olinadi, so'rovdan emas — klient o'zini boshqa tilda
        ko'rsatib boshqa reklamalarni ola olmaydi.
        """
        try:
            slot = str(request.query_params.get("slot") or "").strip().lower()
            channel = _ad_channel(request)
            allowed_types = ANDROID_AD_TYPES_BY_CHANNEL[channel]

            async with session_factory() as session:
                # Autentifikatsiya HAR DOIM birinchi: imzosiz chaqiruv 404
                # emas, 401 olishi kerak — aks holda javob kodining o'zi
                # ma'lumot bo'lib qoladi.
                user = await _user(session, request)

                if slot not in AD_PLACEMENTS:
                    raise AndroidFeatureError("course_ad_not_found", status_code=404)

                # Joy sozlamasi, auditoriya va KUNLIK CHEGARA — hammasi
                # serverda, Mini App bilan bir xil qoida bo'yicha. Chegara
                # qurilmaga emas, Telegram akkauntga: telefonda ikkitasini
                # ko'rgan odamda desktopda nol qoladi.
                placements = AdPlacementService(session)
                status = await placements.status(user, placement=slot, client="android")
                if not status.get("enabled"):
                    raise AndroidFeatureError("course_ad_not_found", status_code=404)
                remaining = status.get("remaining")
                if remaining is not None and remaining <= 0:
                    raise AndroidFeatureError("course_ad_not_found", status_code=404)

                rule = (await placements.get_settings()).rule(slot)
                if rule.audience == AUDIENCE_FREE_ONLY and has_full_access(
                    resolve_state(user)
                ):
                    raise AndroidFeatureError("course_ad_not_found", status_code=404)

                service = placements.ads
                ads = []
                for ad in await placements.list_for_placement(
                    slot, language=getattr(user, "language", None)
                ):
                    payload = service.payload(ad, language=getattr(user, "language", None))
                    payload["placement"] = slot
                    payload["skip_after_seconds"] = rule.skip_after_seconds
                    ads.append(payload)
                if service.media_backup_changed:
                    await session.commit()
            ads = [ad for ad in ads if ad.get("ad_type") in allowed_types]
            if not ads:
                raise AndroidFeatureError("course_ad_not_found", status_code=404)
            return JSONResponse(
                content={"ok": True, "ads": ads, "slot": slot, "channel": channel},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android ad listing failed")
            return _error_response(
                AndroidFeatureError("android_ad_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/ad/view")
    async def android_ad_view(request: Request):
        """Reklama ko'rilganini yozadi.

        Ilgari bu yerda `feature` MAJBURIY edi va u reklama qaysi bo'limni
        ochishini bildirardi. Reklama endi hech narsani ochmaydi, shuning
        uchun talab ham olib tashlandi: ko'rsatish faqat kunlik chegara uchun
        hisoblanadi va `feature` ixtiyoriy tashxis maydoni bo'lib qoldi.

        Yozuv `AdPlacementService` orqali ketadi, `CourseAdService` orqali
        EMAS: ikkinchisi joy nomini eski `start/middle/end` ro'yxati bo'yicha
        normalizatsiya qiladi va `screen_center` ni jimgina `start` ga
        aylantirib yuborardi — ya'ni Android ko'rsatishlari kunlik chegaraga
        umuman qo'shilmasdi.
        """
        try:
            payload = await _validated_payload(request, AndroidAdViewRequest)
            feature = payload.feature.strip().lower()
            placement = normalize_ad_placement(payload.placement)
            async with session_factory() as session:
                user = await _user(session, request)
                level = str(getattr(user, "level", None) or "hsk1").strip().lower()
                result = await AdPlacementService(session).record_view(
                    user,
                    placement=placement,
                    ad_id=payload.ad_id,
                    watched_seconds=payload.watched_seconds,
                    level=level,
                    lesson_order=payload.lesson_order,
                    client="android",
                )
                # `record_view` withholds "ok" for two different reasons: the
                # ad is missing (an error) or it was not watched long enough
                # (not an error — the learner simply stopped). Keep them apart.
                if result.get("error"):
                    raise AndroidFeatureError(str(result["error"]), status_code=404)
                await CourseMiniAppAnalyticsService(session).record_server_event(
                    event_name="course_ad_viewed",
                    telegram_id=actual_telegram_id(user),
                    user_id=getattr(user, "id", None),
                    source="android_ad",
                    level=level,
                    lesson_order=payload.lesson_order,
                    payload={
                        "ad_id": payload.ad_id,
                        "placement": placement,
                        "watched_seconds": payload.watched_seconds,
                        "feature": feature or None,
                    },
                )
                await session.commit()
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android ad view failed")
            return _error_response(
                AndroidFeatureError("android_ad_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/trial/start")
    async def android_trial_start(request: Request):
        """7 kunlik bepul Pro — Android'da ham.

        Trial XARID EMAS, shuning uchun `play` build'ida ham taklif qilinadi:
        do'kon qoidasi ilova ichida tashqi TO'LOVni taqiqlaydi, bepul sinovni
        emas.
        """
        try:
            async with session_factory() as session:
                context = await _context(session, request)
                telegram_id = actual_telegram_id(context.user)
                user = (await UserRepository(session).get_by_telegram_id(telegram_id)
                        if telegram_id is not None else context.user)
                if not user:
                    raise AndroidFeatureError("android_user_not_found", status_code=404)
                risk_service = TrialRiskService(session, settings_obj)
                risk_snapshot = await risk_service.analyze(
                    user,
                    client="android",
                    source="android_trial",
                    installation_key_hash=getattr(
                        getattr(context, "device", None),
                        "installation_key_hash",
                        None,
                    ),
                    remote_ip=request.headers.get("X-Real-IP"),
                )
                risk_decision = risk_service.evaluate(risk_snapshot)
                if risk_decision.denied:
                    logger.info(
                        "trial_risk_denied telegram_id=%s client=android score=%s reasons=%s",
                        user.telegram_id,
                        risk_decision.score,
                        ",".join(risk_decision.reasons),
                    )
                    return JSONResponse(
                        status_code=409,
                        content={"ok": False, "error": REASON_NOT_APPLICABLE},
                        headers={"Cache-Control": "no-store"},
                    )
                result = await ProTrialService(session).start(
                    user, source="android_trial", client="android"
                )
                if not result.get("ok"):
                    return JSONResponse(
                        status_code=409,
                        content=result,
                        headers={"Cache-Control": "no-store"},
                    )
                await risk_service.record_started(user, risk_snapshot)
                await session.commit()
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android trial start failed")
            return _error_response(
                AndroidFeatureError("android_trial_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/trial/status")
    async def android_trial_status(request: Request):
        try:
            async with session_factory() as session:
                context = await _context(session, request)
                telegram_id = actual_telegram_id(context.user)
                user = (await UserRepository(session).get_by_telegram_id(telegram_id)
                        if telegram_id is not None else context.user)
                if not user:
                    raise AndroidFeatureError("android_user_not_found", status_code=404)
                verdict = await ProTrialService(session).eligibility(user)
                if verdict.get("eligible"):
                    risk_service = TrialRiskService(session, settings_obj)
                    risk_snapshot = await risk_service.analyze(
                        user,
                        client="android",
                        source="android_status",
                        installation_key_hash=getattr(
                            getattr(context, "device", None),
                            "installation_key_hash",
                            None,
                        ),
                        remote_ip=request.headers.get("X-Real-IP"),
                    )
                    risk_decision = risk_service.evaluate(risk_snapshot)
                    if risk_decision.denied:
                        verdict = {
                            **verdict,
                            "eligible": False,
                            "reason": REASON_NOT_APPLICABLE,
                        }
                # Same answer as the PWA: the profile card and the onboarding's last page live by it.
                verdict = {**verdict, **ProTrialService.running(user)}
            return JSONResponse(
                content={"ok": True, "trial": verdict},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android trial status failed")
            return _error_response(
                AndroidFeatureError("android_trial_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/hints/dismiss")
    async def android_hint_dismiss(request: Request):
        """Tushuntirish blokchasi yopildi — Android'da ham.

        Mini App bilan bir xil yozuv, bir xil jadval: telefonda yopilgan
        blokcha Mini App'da qayta chiqmaydi. "Bitta boshqaruv, bir nechta
        qurilma" aynan shu.
        """
        try:
            payload = await _validated_payload(request, AndroidHintDismissRequest)
            async with session_factory() as session:
                user = await _user(session, request)
                saved = await MiniAppHintService(session).dismiss(
                    user, payload.hint, client="android"
                )
                if saved:
                    await session.commit()
            return JSONResponse(
                content={"ok": True, "saved": saved},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android hint dismiss failed")
            return _error_response(
                AndroidFeatureError("android_request_invalid", status_code=422)
            )

    @router.get("/api/v3/android/profile")
    async def android_profile(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await StudyMiniAppService(session).get_profile_payload(
                    actor, include_accuracy=request.headers.get("X-HSK-Profile") != "compact",
                )
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android profile failed")
            return _error_response(
                AndroidFeatureError("android_profile_unavailable", status_code=503)
            )

    @router.patch("/api/v3/android/profile")
    async def android_profile_update(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            payload = await _validated_payload(request, AndroidProfileUpdateRequest)
            avatar_key = payload.avatar_key.strip()
            if avatar_key not in ANDROID_PROFILE_AVATARS:
                raise AndroidFeatureError("android_profile_avatar_invalid", status_code=422)

            # Collapse whitespace/control separators before storing a display
            # name. The Telegram username remains immutable in this endpoint.
            display_name = " ".join(payload.display_name.split()).strip()[:80]
            async with session_factory() as session:
                user = await _user(session, request)
                profile = await CourseMiniAppProfileService(session).get_or_create(user.id)
                profile.display_name = display_name or None
                profile.avatar_key = avatar_key
                await session.flush()
                result = await StudyMiniAppService(session).get_profile_payload(
                    user, include_accuracy=request.headers.get("X-HSK-Profile") != "compact",
                )
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android profile update failed")
            return _error_response(
                AndroidFeatureError("android_profile_unavailable", status_code=503)
            )

    # APK checkout uses the Mini App's prices, quote and receipt delivery.
    # The Play flavor never calls these routes and contains no checkout UI.
    async def _android_checkout(session, request: Request):
        await _context(session, request)
        if bot is None:
            raise AndroidFeatureError("android_subscription_unavailable", status_code=503)
        return DesktopSubscriptionService(
            session,
            settings_obj,
            bot=bot,
            source="android_subscription",
            allow_active_paid=True,
        )

    @router.get("/api/v3/android/subscription/checkout/overview")
    async def android_checkout_overview(request: Request):
        try:
            unknown = set(request.query_params.keys()) - {"origin", "provider_entry_id"}
            if unknown:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            origin = str(request.query_params.get("origin") or "").strip()
            if origin and origin not in ANDROID_CHECKOUT_ORIGIN_SOURCES:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            entry_source = ANDROID_CHECKOUT_ORIGIN_SOURCES.get(origin)
            raw_entry_id = request.query_params.get("provider_entry_id")
            provider_entry_id = None
            if raw_entry_id is not None:
                if not raw_entry_id.isascii() or not raw_entry_id.isdecimal() or len(raw_entry_id) > 10:
                    raise AndroidFeatureError("android_request_invalid", status_code=422)
                provider_entry_id = int(raw_entry_id)
                if not 0 < provider_entry_id <= 2147483647:
                    raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                user = await _user(session, request)
                result = await (await _android_checkout(session, request)).overview(
                    _access_token(request),
                    entry_source=entry_source,
                    **({"provider_entry_id": provider_entry_id} if provider_entry_id is not None else {}),
                )
                language = str(result.get("language") or "").strip().lower()
                default_currency = (
                    "RUB"
                    if language == "ru"
                    else "TJS"
                    if language in {"tj", "tg", "tg-cyrl"}
                    else "UZS"
                )
                result["preferred_currency"] = user.subscription_currency
                result["display_currency"] = user.subscription_currency or default_currency
                result = await _localize_android_checkout_prices(
                    session,
                    result,
                    currency=result["display_currency"],
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopSubscriptionError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android checkout overview failed")
            return _error_response(AndroidFeatureError("android_subscription_unavailable", status_code=503))

    @router.get("/api/v3/android/subscription/currency-preference")
    async def android_subscription_currency_preference(request: Request):
        try:
            if request.query_params or await request.body():
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                user = await _user(session, request)
                result = {"ok": True, "currency": user.subscription_currency}
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android subscription currency preference read failed")
            return _error_response(
                AndroidFeatureError("android_subscription_unavailable", status_code=503)
            )

    @router.put("/api/v3/android/subscription/currency-preference")
    async def android_subscription_currency_preference_update(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            payload = await _validated_payload(
                request,
                AndroidSubscriptionCurrencyRequest,
            )
            async with session_factory() as session:
                user = await _user(session, request)
                await UserRepository(session).set_subscription_currency(
                    user,
                    payload.currency,
                )
                if bot is None:
                    raise AndroidFeatureError(
                        "android_subscription_unavailable",
                        status_code=503,
                    )
                checkout = DesktopSubscriptionService(
                    session,
                    settings_obj,
                    bot=bot,
                    source="android_subscription",
                    allow_active_paid=True,
                )
                if checkout._checkout_restriction(user, allow_active_paid=True):
                    raise AndroidFeatureError(
                        "android_subscription_unavailable",
                        status_code=409,
                    )
                price_overview = await checkout.checkout.overview(
                    user,
                    bot=bot,
                    mode="subscription",
                )
                if price_overview.get("pending_payment") is not None:
                    raise AndroidFeatureError(
                        "android_subscription_pending",
                        status_code=409,
                    )
                price_overview = await _localize_android_checkout_prices(
                    session,
                    price_overview,
                    currency=payload.currency,
                )
                await session.commit()
            return JSONResponse(
                content={
                    "ok": True,
                    "currency": payload.currency,
                    "display_currency": payload.currency,
                    "prices": price_overview.get("prices") or {},
                },
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android subscription currency preference update failed")
            return _error_response(
                AndroidFeatureError("android_subscription_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/subscription/checkout/discount-start")
    async def android_checkout_discount_start(request: Request):
        try:
            if request.query_params or await request.body():
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await (await _android_checkout(session, request)).start_discount(
                    _access_token(request),
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopSubscriptionError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android checkout discount start failed")
            return _error_response(AndroidFeatureError("android_subscription_unavailable", status_code=503))

    @router.post("/api/v3/android/subscription/checkout/event")
    async def android_checkout_event(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            payload = await _validated_checkout_payload(request, DesktopSubscriptionEventRequest)
            async with session_factory() as session:
                result = await (await _android_checkout(session, request)).record_event(
                    _access_token(request),
                    attempt_id=payload.attempt_id,
                    stage=payload.stage,
                    plan_type=payload.plan_type,
                    payment_method=payload.payment_method,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopSubscriptionError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android checkout event failed")
            return _error_response(AndroidFeatureError("android_subscription_unavailable", status_code=503))

    @router.post("/api/v3/android/subscription/checkout/quote")
    async def android_checkout_quote(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            payload = await _validated_checkout_payload(request, DesktopSubscriptionQuoteRequest)
            async with session_factory() as session:
                result = await (await _android_checkout(session, request)).quote(
                    _access_token(request),
                    plan_type=payload.plan_type,
                    payment_method=payload.payment_method,
                    card_country=payload.card_country,
                    card_bank=payload.card_bank,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopSubscriptionError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android checkout quote failed")
            return _error_response(AndroidFeatureError("android_subscription_unavailable", status_code=503))

    @router.post("/api/v3/android/subscription/checkout/submit")
    async def android_checkout_submit(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            payload = await _validated_checkout_payload(
                request,
                DesktopSubscriptionSubmitRequest,
                max_body_bytes=MAX_DESKTOP_SUBSCRIPTION_SUBMIT_BODY_BYTES,
            )
            _validate_receipt_data_url(payload.screenshot_data_url)
            async with session_factory() as session:
                result = await (await _android_checkout(session, request)).submit(
                    _access_token(request),
                    plan_type=payload.plan_type,
                    payment_method=payload.payment_method,
                    card_country=payload.card_country,
                    card_bank=payload.card_bank,
                    screenshot_data_url=payload.screenshot_data_url,
                    attempt_id=payload.attempt_id,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopSubscriptionError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android checkout submit failed")
            return _error_response(AndroidFeatureError("android_subscription_unavailable", status_code=503))

    @router.get("/api/v3/android/subscription/overview")
    async def android_subscription_overview(request: Request):
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                user = await _user(session, request)
                profile = await StudyMiniAppService(session).get_profile_payload(user)
                await session.commit()
            return JSONResponse(
                content=_subscription_payload(user, profile, settings_obj),
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android subscription overview failed")
            return _error_response(
                AndroidFeatureError("android_subscription_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/subscription/open")
    async def android_subscription_open(request: Request):
        """
        Hand the learner off to the Telegram subscription flow.

        The bot posts the existing subscription Mini App button into the user's
        chat, so pricing, payment methods and activation all stay in the one
        canonical place. Nothing here grants access: the app only learns where
        to send the learner, and the limits lift on the next server refresh
        once the payment is approved.
        """
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            bot_url = _bot_url(settings_obj)
            if not bot_url:
                raise AndroidFeatureError(
                    "android_subscription_handoff_unavailable", status_code=503
                )
            async with session_factory() as session:
                user = await _user(session, request)
                telegram_id = actual_telegram_id(user)
                if telegram_id is None:
                    raise AndroidFeatureError("payment_telegram_required", status_code=409)
                await SubscriptionEntryAnalyticsService(session).record_entry(
                    telegram_id=telegram_id,
                    user=user,
                    source="android_subscription",
                    mode="subscription",
                    client="android",
                )
                delivered = False
                if bot is not None:
                    delivered = bool(
                        await StudyMiniAppService(session).send_subscription_menu(
                            bot, telegram_id, source="android_subscription"
                        )
                    )
                await session.commit()
            # A failed delivery is not a failed handoff: the learner can still
            # open the bot and reach the same subscription menu there, so the
            # button must not dead-end on a messaging hiccup.
            return JSONResponse(
                content={"ok": True, "bot_url": bot_url, "message_sent": delivered},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android subscription handoff failed")
            return _error_response(
                AndroidFeatureError(
                    "android_subscription_handoff_unavailable", status_code=503
                )
            )

    @router.post("/api/v3/android/practice/start")
    async def android_practice_start(request: Request):
        try:
            payload = await _validated_practice_payload(
                request,
                DesktopPracticeStartRequest,
            )
            _validate_practice_selection(payload)
            async with session_factory() as session:
                actor = await _actor(session, request)
                # Bot berilmaydi: limit ilova ekranida ko'rsatiladi, Telegram'ga
                # alohida xabar ketmaydi (egasi qarori, 2026-09-29).
                practice = practice_service_factory(session)
                result = await practice.start(
                    actor,
                    mode=payload.mode,
                    level=payload.level,
                    lang=payload.language,
                    skill=payload.skill,
                    access_ref=payload.access_ref,
                    ad_supported=payload.ad_supported,
                    analytics_client="android",
                )
            return _service_response(result)
        except (DesktopAuthError, DesktopPracticeError) as exc:
            return _error_response(exc)
        except ValueError:
            return _error_response(
                AndroidFeatureError("android_practice_request_invalid", status_code=422)
            )
        except Exception:
            logger.exception("Android practice start failed")
            return _error_response(
                AndroidFeatureError("android_practice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/practice/complete")
    async def android_practice_complete(request: Request):
        try:
            payload = await _validated_practice_payload(
                request,
                DesktopPracticeCompleteRequest,
                max_body_bytes=MAX_DESKTOP_PRACTICE_COMPLETE_BODY_BYTES,
            )
            _validate_practice_selection(payload)
            async with session_factory() as session:
                actor = await _actor(session, request)
                # Bot berilmaydi: limit ilova ekranida ko'rsatiladi, Telegram'ga
                # alohida xabar ketmaydi (egasi qarori, 2026-09-29).
                practice = practice_service_factory(session)
                result = await practice.complete(
                    actor,
                    session_id=payload.session_id,
                    mode=payload.mode,
                    level=payload.level,
                    lang=payload.language,
                    skill=payload.skill,
                    answers=[
                        {
                            "question_id": item.question_id,
                            "selected_index": int(item.selected),
                        }
                        for item in payload.answers
                    ],
                    access_ref=payload.access_ref,
                    ad_supported=payload.ad_supported,
                    analytics_client="android",
                )
            return _service_response(result)
        except (DesktopAuthError, DesktopPracticeError) as exc:
            return _error_response(exc)
        except ValueError:
            return _error_response(
                AndroidFeatureError("android_practice_request_invalid", status_code=422)
            )
        except Exception:
            logger.exception("Android practice complete failed")
            return _error_response(
                AndroidFeatureError("android_practice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/exams/start")
    async def android_exam_start(request: Request):
        """One HSK exam, from the same service the Mini App's test centre uses.

        Android had only the ten-question level drill here, so the two clients
        handed out different tests under the same name. This delegates to
        `CourseHskExamService`, which owns the exam material, the shuffle seed
        and the daily allowance, so both clients sit the same exam.
        """
        try:
            payload = await _validated_payload(request, AndroidExamStartRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await exam_service_factory(session).start(
                    actor,
                    level=payload.level,
                    lang=payload.language,
                    access_ref=payload.access_ref,
                    ad_supported=payload.ad_supported,
                    analytics_client="android",
                )
                user = await _optional_user(session, request)
                if user:
                    if await assessment_abandoned(session, user.id, str((result.get("session") or {}).get("id", ""))):
                        raise AndroidFeatureError("assistant_assessment_abandoned", status_code=409)
                    await assessment_started(session, user.id, "exam", result)
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except ValueError:
            return _error_response(
                AndroidFeatureError("android_exam_request_invalid", status_code=422)
            )
        except Exception:
            logger.exception("Android exam start failed")
            return _error_response(
                AndroidFeatureError("android_exam_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/exams/complete")
    async def android_exam_complete(request: Request):
        try:
            payload = await _validated_payload(
                request,
                AndroidExamCompleteRequest,
                max_body_bytes=MAX_DESKTOP_PRACTICE_COMPLETE_BODY_BYTES,
            )
            async with session_factory() as session:
                actor = await _actor(session, request)
                user = await _optional_user(session, request)
                if user and await assessment_abandoned(session, user.id, payload.session_id):
                    raise AndroidFeatureError("assistant_assessment_abandoned", status_code=409)
                result = await exam_service_factory(session).complete(
                    actor,
                    session_id=payload.session_id,
                    answers=[
                        {
                            "question_id": item.question_id,
                            "selected_index": int(item.selected_index),
                        }
                        for item in payload.answers
                    ],
                    # Empty means "whatever the session was started with": the
                    # service only uses these to catch a level or language that
                    # changed mid-exam.
                    level=payload.level or None,
                    lang=payload.language or None,
                    analytics_client="android",
                )
                if result.get("ok") and user:
                    await assessment_finished(session, user.id, payload.session_id)
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except ValueError:
            return _error_response(
                AndroidFeatureError("android_exam_request_invalid", status_code=422)
            )
        except Exception:
            logger.exception("Android exam complete failed")
            return _error_response(
                AndroidFeatureError("android_exam_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/mistakes")
    async def android_mistakes(request: Request):
        try:
            unexpected = set(request.query_params) - {"category", "limit", "offset", "view", "lang"}
            if unexpected:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            category = str(request.query_params.get("category") or "").strip().lower()
            if category == "all":
                category = ""
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await mistake_service_factory(session).overview(
                    actor,
                    category=category or None,
                    limit=request.query_params.get("limit", "30"),
                    offset=request.query_params.get("offset", "0"),
                    view=request.query_params.get("view"),
                    language=request.query_params.get("lang"),
                )
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android mistakes overview failed")
            return _error_response(
                AndroidFeatureError("android_mistakes_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/mistakes/review/start")
    async def android_mistake_review_start(request: Request):
        try:
            payload = await _validated_payload(request, AndroidMistakeReviewStartRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await mistake_service_factory(session).start_review(
                    actor,
                    ad_supported=payload.ad_supported,
                    access_ref=payload.access_ref,
                    category=payload.category,
                    formats=payload.formats,
                    language=payload.language,
                    analytics_client="android",
                    local_grading=payload.local_grading,
                )
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android mistake review start failed")
            return _error_response(
                AndroidFeatureError("android_mistakes_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/mistakes/review/answer")
    async def android_mistake_review_answer(request: Request):
        try:
            payload = await _validated_payload(request, AndroidMistakeReviewAnswerRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await mistake_service_factory(session).answer_review_question(
                    actor,
                    session_id=payload.session_id,
                    question_id=payload.question_id,
                    selected_index=(
                        payload.selected_tokens
                        if payload.selected_tokens is not None
                        else payload.selected_index
                    ),
                    analytics_client="android",
                )
            drills.log_local_grading_mismatch(
                "android", "mistakes", payload.question_id, payload.local_correct, result,
            )
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android mistake review answer failed")
            return _error_response(
                AndroidFeatureError("android_mistakes_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/mistakes/review/complete")
    async def android_mistake_review_complete(request: Request):
        try:
            payload = await _validated_payload(
                request,
                AndroidMistakeReviewCompleteRequest,
            )
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await mistake_service_factory(session).complete_review(
                    actor,
                    session_id=payload.session_id,
                    answers=[
                        {
                            "question_id": item.question_id,
                            "selected_index": int(item.selected_index or 0),
                        }
                        for item in payload.answers
                    ],
                    analytics_client="android",
                )
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android mistake review complete failed")
            return _error_response(
                AndroidFeatureError("android_mistakes_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/rating/leaderboard")
    async def android_rating_leaderboard(request: Request):
        try:
            if set(request.query_params) - {"tz"}:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            timezone_offset = learner_zone.learner_offset(request, _timezone_offset(request), settings_obj)
            async with session_factory() as session:
                user = await _user(session, request)
                result = await gamification_service_factory(session).leaderboard(
                    user,
                    limit=MAX_LEADERBOARD_ITEMS,
                    timezone_offset_minutes=timezone_offset,
                )
                await session.commit()
            payload = {
                "ok": True,
                **_public_rating_payload(
                    result,
                    secret=str(
                        getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or ""
                    ),
                ),
            }
            return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android rating leaderboard failed")
            return _error_response(
                AndroidFeatureError("android_rating_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/referral/overview")
    async def android_referral_overview(request: Request):
        try:
            if set(request.query_params) - {"tz"}:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            timezone_offset = learner_zone.learner_offset(request, _timezone_offset(request), settings_obj)
            async with session_factory() as session:
                user = await _user(session, request)
                service = referral_service_factory(session)
                await service.user_repo.ensure_referral_code(user)
                items = await service.list_miniapp_referrals(
                    user,
                    timezone_offset_minutes=timezone_offset,
                    limit=MAX_REFERRAL_ITEMS,
                )
                trial_progress = await service.get_trial_activation_progress(user)
                secret = str(
                    getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or ""
                )
                rows = [
                    _public_android_referral_item(item, secret=secret)
                    for item in items
                    if isinstance(item, dict)
                ]
                activated = sum(1 for row in rows if row["status"] == "active")
                code = str(getattr(user, "referral_code", "") or "")
                await session.commit()

            return JSONResponse(
                content={
                    "ok": True,
                    "code": code,
                    "link": public_apps_url(settings_obj, code, trial=True),
                    "invited": len(rows),
                    "activated": activated,
                    "trial_progress": int(trial_progress or 0),
                    "trial_required": int(REFERRAL_TRIAL_REQUIRED_ACTIVE),
                    "items": rows,
                },
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android referral overview failed")
            return _error_response(
                AndroidFeatureError("android_referral_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/voice/status")
    async def android_voice_status(request: Request):
        try:
            if request.query_params:
                raise VoicePracticeError(
                    "ANDROID_VOICE_REQUEST_INVALID",
                    "Unexpected query parameters.",
                    422,
                )
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await voice_service_factory(session).user_status(actor)
                result["live_available"] = live_voice_available(settings_obj, actual_telegram_id(actor))
            return JSONResponse(content={"ok": True, **result}, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, VoicePracticeError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android voice status failed")
            return _error_response(
                AndroidFeatureError("android_voice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/voice/session/start")
    async def android_voice_start(request: Request):
        try:
            payload = await _validated_voice_payload(request, AndroidVoiceStartRequest)
            if payload.language not in LANGUAGE_NAMES:
                raise VoicePracticeError(
                    "ANDROID_VOICE_REQUEST_INVALID",
                    "Unsupported language.",
                    422,
                )
            if payload.role not in ROLE_PROMPTS:
                raise VoicePracticeError("INVALID_ROLE", "Unknown conversation role.", 422)
            async with session_factory() as session:
                actor = await _actor(session, request)
                if payload.mode == "live" and not live_voice_available(settings_obj, actual_telegram_id(actor)):
                    raise VoicePracticeError("LIVE_UNAVAILABLE", "Live Voice is not available.", 503)
                start_args = {
                    "role": payload.role,
                    "level": payload.level,
                    "language": payload.language,
                    "voice": payload.voice,
                }
                if payload.mode == "live":
                    start_args["mode"] = "live"
                result = await voice_service_factory(session).start_session(
                    actor,
                    **start_args,
                )
            return JSONResponse(content={"ok": True, **result}, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, VoicePracticeError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android voice session start failed")
            return _error_response(
                AndroidFeatureError("android_voice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/voice/message")
    async def android_voice_message(request: Request):
        try:
            payload = await _validated_payload(
                request,
                AndroidVoiceMessageRequest,
                max_body_bytes=MAX_DESKTOP_VOICE_AUDIO_BODY_BYTES,
            )
            typed = payload.text.strip()
            if typed:
                audio_bytes, filename = b"", ""
            else:
                audio_bytes, filename = _decode_audio_data_url(payload.audio_data_url)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await voice_service_factory(session).process_message(
                    actor,
                    session_id=payload.session_id,
                    audio_bytes=audio_bytes,
                    filename=filename,
                    text=typed,
                )
            return JSONResponse(content={"ok": True, **result}, headers={"Cache-Control": "no-store"})
        # A malformed turn is the caller's mistake, not an outage: it must not
        # be reported as "voice unavailable".
        except (DesktopAuthError, AndroidFeatureError, VoicePracticeError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android voice message failed")
            return _error_response(
                AndroidFeatureError("android_voice_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/notifications")
    async def android_notifications(request: Request):
        """Existing owned inbox; reading is never a delivery acknowledgement."""
        try:
            from app.services.course_notification_service import CourseNotificationService
            from app.services.learner_inbox_service import account_inbox
            async with session_factory() as session:
                user = await _user(session, request)
                notifications = await CourseNotificationService(session).list_for_user(user)
                account = await account_inbox(session, user, client="android")
            # Play is consumption-only, including stored Direct/Telegram offers.
            if _ad_channel(request) == "play":
                notifications = [row for row in notifications
                                 if row.get("action") != "subscription"]
                account["notices"] = [row for row in account["notices"]
                                      if row["key"] == "daily_limit_renewed"
                                      and row["action"] == "course"]
                account["payment_action"] = None
            return JSONResponse({**account, "notifications": notifications},
                                headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            from app.services.monitoring.backend import report_server_failure
            report_server_failure("notifications", "server_exception", "v3_android_notifications")
            logger.exception("Android inbox read failed")
            return _error_response(
                AndroidFeatureError("android_inbox_unavailable", status_code=503)
            )

    @router.get("/api/v3/android/challenges")
    async def android_challenges(request: Request):
        try:
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await challenge_service_factory(session).list_for_user(actor)
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android challenge list failed")
            return _error_response(
                AndroidFeatureError("android_challenge_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/challenges")
    async def android_challenge_create(request: Request):
        try:
            payload = await _validated_payload(request, AndroidChallengeCreateRequest)
            async with session_factory() as session:
                user = await _user(session, request)
                # A reference is resolved only inside the caller's visible
                # leaderboard or invited-friends list. It cannot identify or
                # challenge an arbitrary Telegram user.
                board = await gamification_service_factory(session).leaderboard(
                    user,
                    limit=MAX_LEADERBOARD_ITEMS,
                )
                secret = str(
                    getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or ""
                )
                opponent = None
                for row in board.get("leaderboard") or []:
                    if not isinstance(row, dict):
                        continue
                    ref = challenge_ref(
                        row.get("telegram_id"), secret, user_id=row.get("user_id")
                    )
                    if payload.opponent_ref not in {
                        ref, challenge_ref(row.get("telegram_id"), secret)
                    }:
                        continue
                    if actual_telegram_id(row.get("telegram_id")):
                        opponent = int(row["telegram_id"])
                    elif row.get("user_id"):
                        opponent = await UserRepository(session).get_by_user_id(int(row["user_id"]))
                    break
                if opponent is None and actual_telegram_id(user):
                    referrals = await referral_service_factory(
                        session
                    ).list_miniapp_referrals(
                        user,
                        limit=MAX_REFERRAL_ITEMS,
                    )
                    for row in referrals:
                        if not isinstance(row, dict):
                            continue
                        if challenge_ref(row.get("telegram_id"), secret) == payload.opponent_ref:
                            opponent = actual_telegram_id(row.get("telegram_id"))
                            break
                if opponent is None:
                    raise AndroidFeatureError(
                        "challenge_opponent_not_found", status_code=404
                    )
                result = await challenge_service_factory(session).create(
                    actual_telegram_id(user) or user,
                    opponent_telegram_id=opponent,
                    level=payload.level,
                    lang=payload.language,
                    bot=bot,
                )
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android challenge create failed")
            return _error_response(
                AndroidFeatureError("android_challenge_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/challenges/{challenge_id}/respond")
    async def android_challenge_respond(challenge_id: int, request: Request):
        try:
            payload = await _validated_payload(request, AndroidChallengeRespondRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await challenge_service_factory(session).respond(
                    actor,
                    int(challenge_id),
                    payload.action,
                    bot=bot,
                )
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android challenge respond failed")
            return _error_response(
                AndroidFeatureError("android_challenge_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/challenges/{challenge_id}/start")
    async def android_challenge_start(challenge_id: int, request: Request):
        try:
            async with session_factory() as session:
                actor = await _actor(session, request)
                user = await _user(session, request)
                if await assessment_abandoned(session, user.id, f"challenge:{challenge_id}:{user.id}"):
                    raise AndroidFeatureError("assistant_assessment_abandoned", status_code=409)
                result = await challenge_service_factory(session).start(
                    actor,
                    int(challenge_id),
                )
                await assessment_started(session, user.id, "challenge", result)
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android challenge start failed")
            return _error_response(
                AndroidFeatureError("android_challenge_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/challenges/{challenge_id}/submit")
    async def android_challenge_submit(challenge_id: int, request: Request):
        try:
            payload = await _validated_payload(request, AndroidChallengeSubmitRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                user = await _user(session, request)
                if await assessment_abandoned(session, user.id, f"challenge:{challenge_id}:{user.id}"):
                    raise AndroidFeatureError("assistant_assessment_abandoned", status_code=409)
                result = await challenge_service_factory(session).submit(
                    actor,
                    int(challenge_id),
                    [
                        {
                            "question_id": answer.question_id,
                            "selected_index": answer.selected_index,
                        }
                        for answer in payload.answers
                    ],
                    duration_seconds=payload.duration_seconds,
                    bot=bot,
                )
                if result.get("ok"):
                    await assessment_finished(session, user.id, f"challenge:{challenge_id}:{user.id}")
                await session.commit()
            return _service_response(result)
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android challenge submit failed")
            return _error_response(
                AndroidFeatureError("android_challenge_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/practice/gate")
    async def android_drill_gate(request: Request):
        """Mini App ochadigan AYNI eshik.

        Ilgari bu yerda ikkita qo'shimcha yo'l bor edi va ikkalasi ham endi
        noto'g'ri:

        * `access_ref` bilan "reklama ko'rdim, ochib yubor" — reklama endi
          hech narsani ochmaydi, u faqat ko'rsatiladi;
        * "ko'rsatadigan reklama yo'q ekan, bo'limni bepul ochamiz" — bu
          mashq reklamalari olib tashlangach bepul foydalanuvchiga Android'da
          cheksiz mashq berardi, Mini App'da esa o'sha odam paywall ko'rardi.

        Endi javob Mini App'nikining o'zi: bepul urinish sarflanadi, tugagan
        bo'lsa 403 va paywall. Trialni klient `trial/status` dan biladi.
        """
        try:
            payload = await _validated_payload(request, AndroidDrillGateRequest)
            feature = payload.feature
            async with session_factory() as session:
                user = await _user(session, request)
                access = CourseMiniAppAccessService(session)

                # "Free until" is a course-wide gift; it must not quietly cost
                # the learner their one free run of the section.
                policy = await CourseAccessPolicyService(session).get_policy()
                if getattr(user, "status", "") != "blocked" and policy.free_active:
                    return JSONResponse(
                        content={
                            "ok": True,
                            "allowed": True,
                            "is_paid": access.is_paid_user(user),
                            "policy_free": True,
                        },
                        headers={"Cache-Control": "no-store"},
                    )

                result = await access.consume_daily_use(
                    user,
                    feature_key=feature,
                    ref=payload.ref.strip() or None,
                    lifetime=True,
                )
                # consume_daily_use locks users.id FOR UPDATE to protect free
                # allowance counters. Shadow writes with a *second* SQL session
                # and its FK needs a KEY SHARE lock on the same users row.
                # Commit here BEFORE starting the shadow write: otherwise a
                # Google-only learner (new user_id, no telegram_id) can block
                # their own request until the Android client's 30s timeout.
                await session.commit()
                # Shadow is best effort. Do not block real practice because
                # its independent audit write is slow or temporarily unavailable.
                try:
                    await asyncio.wait_for(
                        shadow_compare_gate(
                            session, user=user, feature=feature, legacy=result, client="android"
                        ),
                        timeout=ANDROID_SHADOW_TIMEOUT_SECONDS,
                    )
                except asyncio.TimeoutError:
                    logger.warning("Skipping slow Android shadow comparison for %s", feature)
                if not result.get("allowed"):
                    return JSONResponse(
                        status_code=403,
                        content={
                            "ok": False,
                            "error": result.get("error") or "free_feature_limit_reached",
                            "is_paid": bool(result.get("is_paid", False)),
                            **result,
                            "reset_at": result.get("reset_at"),
                            # Shakl SAQLANADI, javobi esa endi doim "yo'q":
                            # do'kondagi eski build shu kalitni o'qiydi va
                            # bo'lmagan reklamani kutib qolmasligi kerak.
                            "ad": {"available": False, "limited": False},
                        },
                        headers={"Cache-Control": "no-store"},
                    )
            return JSONResponse(
                content={
                    "ok": True,
                    "allowed": True,
                    "is_paid": bool(result.get("is_paid", False)),
                    "remaining": result.get("remaining"),
                },
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android drill gate failed")
            return _error_response(
                AndroidFeatureError("android_practice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/practice/words")
    async def android_drill_words(request: Request):
        """The words the learner is due to drill, chosen by the server.

        Android used to build these sections from a different generator than
        the Mini App, so the same learner practised two different sets. This is
        the Mini App's own adviser; an empty list is not a failure — the client
        falls back to its dictionary and the drill still runs.
        """
        try:
            payload = await _validated_payload(request, AndroidDrillWordsRequest)
            async with session_factory() as session:
                user = await _user(session, request)
                plan = await mastery_service_factory(session).drill_words(
                    user,
                    skill=payload.feature,
                    limit=payload.limit,
                )
                await session.commit()
            return JSONResponse(
                content={"ok": True, **plan},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android drill words failed")
            return _error_response(
                AndroidFeatureError("android_practice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/practice/report")
    async def android_drill_report(request: Request):
        """What a client-built drill produced: mistakes and review outcomes."""
        try:
            payload = await _validated_payload(request, AndroidDrillReportRequest)
            async with session_factory() as session:
                user = await _user(session, request)
                recorded = 0
                if payload.mistakes:
                    recorded = await drill_service_factory(session).record(
                        user,
                        feature=payload.feature,
                        level=payload.level or str(getattr(user, "level", "") or ""),
                        language=payload.language
                        or str(getattr(user, "language", "") or ""),
                        entries=[
                            {"hanzi": entry.hanzi, "selected": entry.selected}
                            for entry in payload.mistakes
                        ],
                    )
                scheduled = 0
                if payload.results and payload.feature in MASTERY_FEATURES:
                    scheduled = await mastery_service_factory(session).record_drill(
                        user,
                        skill=payload.feature,
                        results=[
                            {"hanzi": entry.hanzi, "correct": entry.correct}
                            for entry in payload.results
                        ],
                        # Bu mashqlarni klient baholaydi.
                        source="practice",
                    )
                await session.commit()
            return JSONResponse(
                content={"ok": True, "recorded": recorded, "scheduled": scheduled},
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android drill report failed")
            return _error_response(
                AndroidFeatureError("android_practice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/voice/pronounce")
    async def android_voice_pronounce(request: Request):
        """Score one spoken phrase.

        Starter 0 asks the learner to repeat after the teacher, and the Mini
        App checks what they actually said before awarding the speaking bonus.
        Android had no way to ask, so the step was a button that believed
        anyone who pressed it.
        """
        try:
            payload = await _validated_voice_payload(
                request,
                DesktopVoicePronounceRequest,
                max_body_bytes=MAX_DESKTOP_VOICE_AUDIO_BODY_BYTES,
            )
            audio_bytes, filename = _decode_audio_data_url(payload.audio_data_url)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await voice_service_factory(session).score_pronunciation(
                    actor,
                    target=payload.target,
                    target_pinyin=payload.target_pinyin,
                    audio_bytes=audio_bytes,
                    filename=filename,
                    language=payload.language,
                    level=payload.level,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError, VoicePracticeError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android voice pronounce failed")
            return _error_response(
                AndroidFeatureError("android_voice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/voice/session/end")
    async def android_voice_end(request: Request):
        try:
            payload = await _validated_voice_payload(request, DesktopVoiceEndRequest)
            async with session_factory() as session:
                actor = await _actor(session, request)
                result = await voice_service_factory(session).end_session(
                    actor,
                    payload.session_id,
                )
            return JSONResponse(content={"ok": True, **result}, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, VoicePracticeError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Android voice session end failed")
            return _error_response(
                AndroidFeatureError("android_voice_unavailable", status_code=503)
            )

    @router.post("/api/v3/android/bug-report")
    async def android_bug_report(request: Request):
        admission = None
        try:
            if request.query_params:
                raise AndroidFeatureError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                user = await _user(session, request)
                report = await _validated_payload(
                    request,
                    AndroidBugReportRequest,
                    max_body_bytes=MAX_ANDROID_BUG_REPORT_BODY_BYTES,
                )
            screenshot = _bug_report_image(report.screenshot_data_url)
            now = time.monotonic()
            if getattr(settings_obj, "ADMIN_PWA_ENABLED", False):
                try:
                    admission = await reserve_native_report(session_factory, user_id=user.id,
                        description=report.description, app_version=report.app_version,
                        screen=report.screen, screenshot=screenshot,
                        submitted_platform="android")
                except NativeReportRateLimited:
                    raise AndroidFeatureError("android_bug_report_rate_limited", status_code=429)
                if admission.already_sent:
                    return JSONResponse(content={"ok": True}, headers={"Cache-Control": "no-store"})
            elif now - bug_report_last_sent.get(user.id, -1e12) < 60:
                raise AndroidFeatureError("android_bug_report_rate_limited", status_code=429)
            if bot is None:
                raise AndroidFeatureError("android_bug_report_unavailable", status_code=503)
            recipient_ids = AdminNotifyService()._feedback_recipient_ids()
            if not recipient_ids:
                raise AndroidFeatureError("android_bug_report_unavailable", status_code=503)
            heading = (
                "🚩 HSK AI Android — AI kontent shikoyati"
                if report.screen in {"ai_assistant", "ai_voice"}
                else "🐞 HSK AI Android — muammo xabari"
            )
            message = (
                f"{heading}\n"
                f"👤 {escape(str(user.full_name or '-'))}\n"
                f"🆔 User ID: {user.id}\n"
                f"Telegram: {user.telegram_id or '—'}\n"
                f"📱 Versiya: {escape(report.app_version)}\n"
                f"📍 Ekran: {escape(report.screen)}\n\n"
                f"📝 {escape(report.description)}"
            )
            delivered = 0
            for chat_id in recipient_ids:
                try:
                    if screenshot is not None:
                        await bot.send_photo(
                            chat_id=chat_id,
                            photo=BufferedInputFile(screenshot, filename="android-bug-report.jpg"),
                            caption=heading,
                        )
                    await bot.send_message(chat_id=chat_id, text=message)
                    delivered += 1
                except Exception as exc:
                    logger.error("Android bug report delivery failed (%s)", type(exc).__name__)
            if not delivered:
                raise AndroidFeatureError("android_bug_report_unavailable", status_code=503)
            if admission is not None:
                await finish_native_report(session_factory, admission.report_id, delivered=True)
            else:
                bug_report_last_sent[user.id] = now
            return JSONResponse(
                content={"ok": True}, headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, AndroidFeatureError) as exc:
            failure = exc
        except Exception as exc:
            # SQL exceptions may contain description/image parameters. Never
            # write request content or native bearer material into logs.
            logger.error("Android bug report failed (%s)", type(exc).__name__)
            failure = AndroidFeatureError("android_bug_report_unavailable", status_code=503)
        if admission is not None:
            try:
                await finish_native_report(session_factory, admission.report_id, delivered=False)
            except Exception as exc:
                logger.error("Native report outcome unavailable (%s)", type(exc).__name__)
        return _error_response(failure)

    @router.post("/api/v3/android/feedback/prepare")
    async def android_activity_feedback_prepare(request: Request):
        from app.services.activity_feedback_service import ActivityFeedbackError, ActivityFeedbackService
        try:
            data = await _validated_payload(request, AndroidActivityFeedbackPrepare)
            async with session_factory() as db:
                actor = await _user(db, request)
                payload = await ActivityFeedbackService(db).prepare(actor.id, data)
            return JSONResponse({"ok": True, "ordinary": payload}, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError, ActivityFeedbackError) as exc:
            return _error_response(exc)

    @router.post("/api/v3/android/feedback/submit")
    async def android_activity_feedback_submit(request: Request):
        from app.services.activity_feedback_service import ActivityFeedbackError, ActivityFeedbackService
        try:
            data = await _validated_payload(request, AndroidActivityFeedbackSubmit)
            async with session_factory() as db:
                actor = await _user(db, request)
                learner, feedback = await ActivityFeedbackService(db).submit(
                    actor.id, data, platform="android",
                )
            if bot is not None:
                try:
                    await AdminNotifyService().notify_bot_feedback(
                        bot=bot, feedback=feedback, user=learner, platform="android",
                    )
                except Exception:
                    logger.exception("Android ordinary feedback admin notice failed")
            return JSONResponse({"ok": True, "feedback_id": data.feedback_id, "completed": True},
                                headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, AndroidFeatureError, ActivityFeedbackError) as exc:
            return _error_response(exc)

    return router
