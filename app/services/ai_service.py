import base64
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Optional

from app.services.ai_provider import AIProviderChain
from app.services.course_levels import ai_level_context

# Both transcription providers hand the prompt back as if it were speech when
# the audio is short, quiet or unclear, usually wrapped in a context marker of
# their own. Nothing in this codebase ever sends "###", so any such block in a
# transcript is the model talking to itself, not the learner.
_PROMPT_ECHO_BLOCKS = (
    re.compile(r"context\s*:\s*#{2,}.*?#{2,}", re.IGNORECASE | re.DOTALL),
    re.compile(r"#{2,}\s*transcribe only.*?#{2,}", re.IGNORECASE | re.DOTALL),
)

_MIN_ECHO_CHUNK = 24


def _strip_prompt_echo(text: str, prompt: str) -> str:
    """Remove the STT prompt from a transcript that echoed it back.

    The echo can land before or after the real speech, so the prompt is cut out
    wherever it sits and the remainder is kept. Matching is literal — the
    provider's marker, then the prompt's own sentences — because a heuristic
    here would eventually delete something the learner actually said.

    An empty result is correct and expected: callers already treat it as
    "no speech detected" rather than feeding the garbage to the tutor.
    """
    cleaned = text or ""
    for pattern in _PROMPT_ECHO_BLOCKS:
        cleaned = pattern.sub(" ", cleaned)
    # The same echo also arrives bare, without the provider's marker. Take the
    # full stop with each sentence, otherwise the separators survive as a trail
    # of stray dots in front of the real speech.
    for sentence in (part.strip() for part in (prompt or "").split(".")):
        if len(sentence) >= _MIN_ECHO_CHUNK:
            cleaned = cleaned.replace(f"{sentence}.", " ").replace(sentence, " ")
    return re.sub(r"\s+", " ", cleaned).strip()


@dataclass(frozen=True)
class AIUsageResult:
    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class AIService:
    def __init__(self):
        self.chain = AIProviderChain()
        self.prompt_path = Path("app/prompts/qa_system.txt")

    # Promptga til KODI ("tj") emas, nomi va yozuvi qo'yiladi. Kod qo'yilganda
    # model "reply in tj" ni noaniq tushunib, javobni tojikcha + lotin
    # transliteratsiya + inglizcha izoh qilib berardi.
    LANGUAGE_NAMES = {
        "tj": "Tajik (Cyrillic script)",
        "uz": "Uzbek (Latin script)",
        "ru": "Russian",
    }

    def _language_name(self, user_language: str) -> str:
        return self.LANGUAGE_NAMES.get(
            str(user_language or "").strip().lower(),
            self.LANGUAGE_NAMES["ru"],
        )

    def _build_system_prompt(self, user_language: str, user_level: str) -> str:
        template = self.prompt_path.read_text(encoding="utf-8")
        return template.format(
            user_language=self._language_name(user_language),
            user_level=user_level,
            level_context=ai_level_context(user_level),
        )

    def _usage_value(self, usage, *names: str) -> int:
        if not usage:
            return 0
        for name in names:
            value = getattr(usage, name, None)
            if value is None and isinstance(usage, dict):
                value = usage.get(name)
            if value is not None:
                try:
                    return int(value)
                except (TypeError, ValueError):
                    return 0
        return 0

    def _result_from_response(self, response, model: str, content: str) -> AIUsageResult:
        usage = getattr(response, "usage", None)
        prompt_tokens = self._usage_value(usage, "prompt_tokens", "input_tokens")
        completion_tokens = self._usage_value(usage, "completion_tokens", "output_tokens")
        total_tokens = self._usage_value(usage, "total_tokens")
        if not total_tokens:
            total_tokens = prompt_tokens + completion_tokens
        return AIUsageResult(
            content=content or "",
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    async def complete_messages_with_usage(
        self,
        *,
        messages,
        openai_model: str,
        max_completion_tokens: int | None = None,
        temperature: float | None = None,
        frequency_penalty: float | None = None,
        presence_penalty: float | None = None,
        response_format=None,
        gemini_model: str | None = None,
    ) -> AIUsageResult:
        """Umumiy chat chaqiruvi — Gemini asosiy, OpenAI zaxira (provayder zanjiri orqali).

        `openai_model` — OpenAI ishlatilganda qaysi model (asl xatti-harakat saqlanadi).
        `gemini_model` — berilsa admin global tanlovi o'rniga shu Gemini modeli ishlatiladi.
        """
        response, model_used = await self.chain.chat_completion(
            openai_model=openai_model,
            messages=messages,
            max_completion_tokens=max_completion_tokens,
            temperature=temperature,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
            response_format=response_format,
            gemini_model=gemini_model,
        )
        return self._result_from_response(
            response=response,
            model=model_used,
            content=response.choices[0].message.content or "",
        )

    async def generate_reply_with_usage(
        self,
        text: str,
        user_language: str,
        user_level: str,
        history: Optional[List[Dict[str, str]]] = None,
        model_override: str = None,
        max_completion_tokens: int | None = None,
    ) -> AIUsageResult:
        system_prompt = self._build_system_prompt(
            user_language=user_language,
            user_level=user_level,
        )

        messages = [
            {
                "role": "system",
                "content": system_prompt,
            }
        ]

        if history:
            for msg in history:
                role = msg.get("role")
                content = msg.get("content")
                if role in ("system", "user", "assistant") and content:
                    messages.append(
                        {
                            "role": role,
                            "content": content,
                        }
                    )

        messages.append(
            {
                "role": "user",
                "content": text,
            }
        )

        model = model_override or "o4-mini"
        return await self.complete_messages_with_usage(
            messages=messages,
            openai_model=model,
            max_completion_tokens=max_completion_tokens,
        )

    async def generate_reply(
        self,
        text: str,
        user_language: str,
        user_level: str,
        history: Optional[List[Dict[str, str]]] = None,
        model_override: str = None,
        max_completion_tokens: int | None = None,
    ) -> str:
        result = await self.generate_reply_with_usage(
            text=text,
            user_language=user_language,
            user_level=user_level,
            history=history,
            model_override=model_override,
            max_completion_tokens=max_completion_tokens,
        )
        return result.content

    async def generate_vision_reply_with_usage(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        model: str = "o4-mini",
    ) -> AIUsageResult:
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")
        data_url = f"data:{mime_type};base64,{image_b64}"

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ]
        return await self.complete_messages_with_usage(
            messages=messages,
            openai_model=model,
        )

    async def generate_vision_reply(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
    ) -> str:
        result = await self.generate_vision_reply_with_usage(
            image_bytes=image_bytes,
            mime_type=mime_type,
            prompt=prompt,
        )
        return result.content

    async def transcribe_voice_with_usage(
        self,
        audio_bytes: bytes,
        filename: str,
        user_language: str,
        user_level: str,
        speech_hint: str | None = None,
        gemini_model: str | None = None,
        expect_chinese: bool = False,
        pronunciation: bool = False,
    ) -> AIUsageResult:
        lang_labels = {
            "tj": "Tajik",
            "uz": "Uzbek",
            "ru": "Russian",
        }
        primary_lang = lang_labels.get(user_language, "Russian")
        if expect_chinese:
            # AI Voice va talaffuz mashqida o'quvchi FAQAT xitoycha gapiradi.
            # Ilgari bu yerda ham "Likely {ona tili} or Chinese" deyilardi va
            # model xitoycha nutqni kirill/lotin harflarga o'girib yozardi
            # (masalan "huǒguō" -> "Хуагу"). Shundan keyin AI javobi ham,
            # tuzatish ham mutlaqo boshqa narsa haqida chiqardi.
            prompt = (
                "Transcribe only, do not translate. The speaker is a Chinese learner "
                f"practising SPOKEN CHINESE (level {user_level}). Write everything they say "
                "in Chinese characters (Hanzi). NEVER transliterate Chinese into Cyrillic or "
                "Latin letters, and never write pinyin. If a fragment is clearly not Chinese, "
                "keep it in its own script. Output nothing but the transcript."
            )
        else:
            prompt = (
                "Transcribe only, do not translate. "
                f"Likely {primary_lang} or Chinese, level {user_level}. "
                "Keep Chinese, pinyin, names, numbers, and short mixed-language phrases."
            )
        if speech_hint:
            prompt += (
                f" Pronunciation target hint: {speech_hint[:180]}. "
                "Use the hint only to resolve unclear Chinese sounds; do not copy it if it was not spoken."
            )

        mime_type = {
            ".aac": "audio/aac",
            ".m4a": "audio/mp4",
            ".mp4": "audio/mp4",
            ".ogg": "audio/ogg",
            ".webm": "audio/webm",
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
        }.get(Path(filename).suffix.lower(), "application/octet-stream")

        text, usage, model_used = await self.chain.transcribe(
            audio_bytes=audio_bytes,
            filename=filename,
            mime_type=mime_type,
            prompt=prompt,
            gemini_model=gemini_model,
            **({"pronunciation": True} if pronunciation else {}),
        )
        # Untrusted output: an echoed prompt reaches the tutor as if the learner
        # had said it, which both scores as real speech and steers the reply.
        text = _strip_prompt_echo(text, prompt)
        total_tokens = usage.get("total_tokens", 0) or (
            usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
        )
        return AIUsageResult(
            content=text,
            model=model_used,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=total_tokens,
        )

    async def transcribe_voice(
        self,
        audio_bytes: bytes,
        filename: str,
        user_language: str,
        user_level: str,
        speech_hint: str | None = None,
    ) -> str:
        result = await self.transcribe_voice_with_usage(
            audio_bytes=audio_bytes,
            filename=filename,
            user_language=user_language,
            user_level=user_level,
            speech_hint=speech_hint,
        )
        return result.content

    async def translate_voice_with_usage(
        self,
        transcript: str,
        user_language: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> AIUsageResult:
        lang_labels = {
            "tj": "Tajik",
            "uz": "Uzbek",
            "ru": "Russian",
        }
        target_lang = lang_labels.get(user_language, "Russian")
        model = "gpt-4o-mini"
        has_chinese = any("\u4e00" <= char <= "\u9fff" for char in transcript)
        direction = (
            f"The latest transcript contains Chinese. Translate only the latest transcript into {target_lang}."
            if has_chinese
            else "The latest transcript is not Chinese. Interpret only the latest transcript into natural Simplified Chinese."
        )

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a context-aware Chinese conversation interpreter for real-life dialogue. "
                    f"The user's interface language is {target_lang}. "
                    f"{direction} "
                    "Use recent context only to resolve pronouns, tone, missing objects, and situation. "
                    "Never answer the speaker's question, never continue the chat, and never translate older messages. "
                    "Return only the translation text. Do not add labels, markdown, alternatives, explanations, or quotes. "
                    "If a word is unclear, keep the closest natural meaning and preserve uncertainty briefly."
                ),
            }
        ]

        if history:
            context_lines = []
            for msg in history[-6:]:
                role = msg.get("role")
                content = (msg.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    context_lines.append(f"{role}: {content}")
            if context_lines:
                messages.append(
                    {
                        "role": "system",
                        "content": (
                            "Recent context for disambiguation only. "
                            "Do not translate these lines unless they are repeated in the latest transcript.\n"
                            + "\n".join(context_lines)
                        ),
                    }
                )

        messages.append(
            {
                "role": "user",
                "content": transcript,
            }
        )

        return await self.complete_messages_with_usage(
            messages=messages,
            openai_model=model,
            max_completion_tokens=300,
        )
