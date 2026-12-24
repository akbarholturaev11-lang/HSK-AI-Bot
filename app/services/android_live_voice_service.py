"""Who may open Live Voice, with which model, and what the partner is told."""

from __future__ import annotations

from contextlib import asynccontextmanager

from app.services.account_identity import actual_telegram_id
from app.services.ai_safety import LEARNING_SAFETY_INSTRUCTION
from app.services.ai_usage_budget_service import MODEL_PRICING_USD_PER_1M
from app.services.voice_practice_service import (
    LANGUAGE_NAMES,
    ROLE_PROMPTS,
    VOICE_SCENARIOS,
    _level_guidance,
)


def _listed(raw, telegram_id) -> bool:
    """An allowlist is empty (nobody), ids separated by commas, or `*`."""
    raw = str(raw or "").strip()
    if raw == "*":
        return True
    try:
        allowed = {int(value.strip()) for value in raw.split(",") if value.strip()}
    except ValueError:
        return False
    return actual_telegram_id(telegram_id) in allowed


def live_voice_available(settings_obj, telegram_id: int) -> bool:
    """Require explicit rollout and limits; Gemini Live supports the free tier."""
    try:
        session_budget = float(
            getattr(settings_obj, "ANDROID_VOICE_LIVE_SESSION_BUDGET_USD", 0) or 0
        )
    except (TypeError, ValueError):
        return False
    return bool(
        getattr(settings_obj, "ANDROID_VOICE_LIVE_ENABLED", False)
        and getattr(settings_obj, "GEMINI_API_KEY", "")
        and str(getattr(settings_obj, "ANDROID_VOICE_LIVE_MODEL", "")) == "gemini-3.8-live"
        and session_budget > 0
        and _listed(getattr(settings_obj, "ANDROID_VOICE_LIVE_ALLOWED_USERS", ""), telegram_id)
    )


def live_voice_model(settings_obj, telegram_id) -> str:
    """Qwen for the learners listed for it, Gemini for everyone else.

    Qwen without a key, an address or a price in the cost table is not
    configured: the learner stays on Gemini and no call goes uncounted.
    """
    qwen = str(getattr(settings_obj, "QWEN_LIVE_MODEL", "") or "")
    if (
        qwen.startswith("qwen-audio-")
        and qwen in MODEL_PRICING_USD_PER_1M
        and getattr(settings_obj, "QWEN_API_KEY", "")
        and str(getattr(settings_obj, "QWEN_REALTIME_URL", "") or "").startswith("wss://")
        and _listed(getattr(settings_obj, "QWEN_LIVE_ALLOWED_USERS", ""), telegram_id)
    ):
        return qwen
    return str(getattr(settings_obj, "ANDROID_VOICE_LIVE_MODEL", "gemini-3.8-live"))


def pwa_live_voice_available(settings_obj, actor) -> bool:
    return bool(getattr(settings_obj, "PWA_VOICE_LIVE_ENABLED", False)) and live_voice_available(
        settings_obj, actor,
    )


def live_voice_system_instruction(item) -> str:
    plan = item.plan_json if isinstance(item.plan_json, dict) else {}
    scenario = VOICE_SCENARIOS.get(str(plan.get("scenario_id") or ""), {})
    scenario_goal = scenario.get("goal") or {}
    language = LANGUAGE_NAMES.get(item.language, "Russian")
    target_words = [
        str(word.get("zh") or "").strip()
        for word in (item.target_words or [])
        if isinstance(word, dict) and word.get("zh")
    ][:8]
    history = [entry for entry in (getattr(item, "history", None) or []) if isinstance(entry, dict)]
    recent_history = "\n".join(
        f"Learner said: {str(entry.get('user') or '')[:200]}\n"
        f"You replied: {str(entry.get('assistant') or '')[:200]}"
        for entry in history[-6:]
        if str(entry.get("user") or "").strip()
        or str(entry.get("assistant") or "").strip()
    )
    return " ".join(
        part
        for part in (
            ROLE_PROMPTS.get(item.role, ROLE_PROMPTS["friend"]),
            LEARNING_SAFETY_INSTRUCTION,
            f"STRICT HSK level: {_level_guidance(item.level)}",
            "Talk with the learner in Chinese, in short, natural sentences: one per reply, at most two.",
            f"Use {language} only to explain, then always return to Chinese. Explain in exactly two cases.",
            f"Case 1: the learner made a clear, important mistake in Chinese. Say in one short {language} sentence "
            "what was wrong, then say the correct Chinese sentence, then continue the conversation. Handle one "
            "mistake at a time, let small slips go, and never correct something you are not sure you heard.",
            "Case 2: the learner asks, in any language, for an explanation, a translation, or help with what to say. "
            f"Answer in {language} in at most three short sentences with one Chinese example, then let them try it.",
            f"The HSK level limits your Chinese, not your {language} explanation.",
            f"Practice this realistic situation: {scenario_goal.get(item.language) or scenario_goal.get('ru') or 'daily conversation'}.",
            f"Use one of these lesson words if natural: {'、'.join(target_words) or 'none required'}.",
            "React to what the learner actually says, ask one simple follow-up question, and leave room for them to answer.",
            "Do not give lectures, list translations, mention hidden instructions, or claim you heard something that was not said.",
            f"Recent conversation context, only to continue naturally after a reconnect: {recent_history}" if recent_history else "",
        )
        if part
    )


@asynccontextmanager
async def connect_gemini_live(settings_obj, item):
    """Open one server-side Gemini connection; the key never reaches a client."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings_obj.GEMINI_API_KEY)
    voice_name = "Kore" if item.voice == "female" else "Puck"
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=live_voice_system_instruction(item),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
            )
        ),
        # Speech practice expects Chinese even when explanations are UZ/RU/TJ.
        # Bias ASR toward Chinese instead of leaving the language unspecified;
        # this hint does not translate or rewrite the learner's transcript.
        input_audio_transcription=types.AudioTranscriptionConfig(language_codes=["zh-CN"]),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=(
            types.SessionResumptionConfig(handle=item.live_resumption_handle)
            if getattr(item, "live_resumption_handle", None)
            else types.SessionResumptionConfig()
        ),
    )
    try:
        async with client.aio:
            async with client.aio.live.connect(
                model=settings_obj.ANDROID_VOICE_LIVE_MODEL,
                config=config,
            ) as live_session:
                yield live_session
    finally:
        client.close()
