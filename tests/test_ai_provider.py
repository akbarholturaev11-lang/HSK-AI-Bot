import asyncio
import base64
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from google import genai
from google.genai import types

from app.services import ai_provider
from app.services.ai_provider import AIProviderChain, GEMINI_MODEL_OPTIONS
from app.services.ai_usage_budget_service import MODEL_PRICING_USD_PER_1M


def _mock_response():
    resp = MagicMock()
    message = MagicMock()
    message.content = "javob"
    choice = MagicMock()
    choice.message = message
    resp.choices = [choice]
    resp.usage = MagicMock(prompt_tokens=5, completion_tokens=7, total_tokens=12)
    return resp


def _build_chain(*, gemini=False, openai=False, gemini_side_effect=None, openai_side_effect=None):
    """__init__ ni chetlab o'tib, mijozlarni mock bilan quramiz (real API kalit kerak emas)."""
    chain = AIProviderChain.__new__(AIProviderChain)
    chain._gemini_key = "gemini" if gemini else None
    chain._openai_key = "openai" if openai else None
    chain._gemini_native = None
    if gemini:
        chain._gemini_compat = MagicMock()
        chain._gemini_compat.chat.completions.create = AsyncMock(
            return_value=_mock_response(), side_effect=gemini_side_effect
        )
    else:
        chain._gemini_compat = None
    if openai:
        chain._openai = MagicMock()
        chain._openai.chat.completions.create = AsyncMock(
            return_value=_mock_response(), side_effect=openai_side_effect
        )
    else:
        chain._openai = None
    return chain


class AIProviderChainTests(unittest.IsolatedAsyncioTestCase):
    async def test_pronunciation_reserves_time_and_cancels_stalled_primary(self):
        chain = _build_chain(gemini=True, openai=True)
        budgets = []
        cancelled = asyncio.Event()
        async def stall(**kwargs):
            try:
                await asyncio.sleep(10)
            finally:
                cancelled.set()

        wait_for = asyncio.wait_for
        async def short_wait(call, timeout):
            budgets.append(timeout)
            return await wait_for(call, 0.02)

        chain._gemini_transcribe = stall
        chain._openai_transcribe = AsyncMock(return_value=("你好", {}, "fallback"))
        with patch.object(ai_provider.settings, "GEMINI_API_KEY", "synthetic"), \
                patch.object(asyncio, "wait_for", short_wait):
            out = await chain.transcribe(audio_bytes=b"x", filename="x", mime_type="audio/wav",
                                         prompt="", gemini_model="test", pronunciation=True)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(budgets[0], 14)
        self.assertEqual(out[2], "fallback")
        chain._openai_transcribe.assert_awaited_once()

    async def test_native_success_never_builds_unused_http_clients(self):
        with patch.object(ai_provider.settings, "GEMINI_API_KEY", "synthetic"), \
                patch.object(ai_provider.settings, "OPENAI_API_KEY", "synthetic"):
            chain = AIProviderChain()
            self.assertTrue(chain.available)
            chain._gemini_transcribe = AsyncMock(return_value=("你好", {}, "native"))
            out = await chain.transcribe(audio_bytes=b"x", filename="x", mime_type="audio/wav",
                                         prompt="", gemini_model="test", pronunciation=True)
            self.assertEqual(out[2], "native")
            self.assertNotIn("_openai", vars(chain))
            self.assertNotIn("_gemini_compat", vars(chain))

    async def test_native_transcription_preserves_audio_prompt_and_billed_usage_with_real_sdk(self):
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "candidates": [{"content": {"parts": [{"text": "你好"}], "role": "model"}}],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 3, "totalTokenCount": 15},
            })

        client = genai.Client(
            api_key="test-only",
            http_options=types.HttpOptions(
                async_client_args={"transport": httpx.MockTransport(respond)},
            ),
        )
        chain = _build_chain()
        chain._gemini_native = client
        try:
            async with client.aio:
                text, usage, model = await chain._gemini_transcribe(
                    audio_bytes=b"synthetic-audio",
                    mime_type="audio/mp4",
                    prompt="Transcribe Chinese as Hanzi.",
                    model=ai_provider.GEMINI_FAST_MODEL,
                )
        finally:
            client.close()

        self.assertEqual(text, "你好")
        self.assertEqual(usage, {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15})
        self.assertEqual(model, ai_provider.GEMINI_FAST_MODEL)
        self.assertEqual(len(requests), 1)
        parts = requests[0]["contents"][0]["parts"]
        self.assertEqual(base64.b64decode(parts[0]["inlineData"]["data"]), b"synthetic-audio")
        self.assertEqual(parts[0]["inlineData"]["mimeType"], "audio/mp4")
        self.assertEqual(parts[1]["text"], "Transcribe Chinese as Hanzi.")

    async def test_gemini_primary_used_and_params_normalized(self):
        chain = _build_chain(gemini=True, openai=True)
        _, model_used = await chain.chat_completion(
            openai_model="gpt-4o-mini",
            messages=[{"role": "user", "content": "salom"}],
            max_completion_tokens=100,
            temperature=0.5,
            frequency_penalty=0.5,
            presence_penalty=0.3,
            response_format={"type": "json_object"},
            gemini_model="gemini-2.5-flash",
        )
        self.assertEqual(model_used, "gemini-2.5-flash")
        chain._openai.chat.completions.create.assert_not_awaited()
        req = chain._gemini_compat.chat.completions.create.call_args.kwargs
        # Gemini OpenAI-mos endpointi max_tokens ishlatadi, penalties uzatilmaydi
        self.assertEqual(req["model"], "gemini-2.5-flash")
        self.assertEqual(req["max_tokens"], 100)
        self.assertNotIn("max_completion_tokens", req)
        self.assertNotIn("frequency_penalty", req)
        self.assertNotIn("presence_penalty", req)
        self.assertEqual(req["temperature"], 0.5)
        self.assertEqual(req["response_format"], {"type": "json_object"})

    async def test_openai_fallback_when_gemini_fails(self):
        chain = _build_chain(gemini=True, openai=True, gemini_side_effect=RuntimeError("gemini down"))
        _, model_used = await chain.chat_completion(
            openai_model="o4-mini",
            messages=[{"role": "user", "content": "salom"}],
            max_completion_tokens=200,
            gemini_model="gemini-2.5-pro",
        )
        self.assertEqual(model_used, "o4-mini")
        chain._gemini_compat.chat.completions.create.assert_awaited_once()
        chain._openai.chat.completions.create.assert_awaited_once()
        req = chain._openai.chat.completions.create.call_args.kwargs
        # OpenAI asl xatti-harakati: max_completion_tokens, max_tokens EMAS
        self.assertEqual(req["model"], "o4-mini")
        self.assertEqual(req["max_completion_tokens"], 200)
        self.assertNotIn("max_tokens", req)

    async def test_only_openai_when_no_gemini_key(self):
        chain = _build_chain(gemini=False, openai=True)
        _, model_used = await chain.chat_completion(
            openai_model="gpt-4o-mini",
            messages=[{"role": "user", "content": "salom"}],
        )
        self.assertEqual(model_used, "gpt-4o-mini")
        chain._openai.chat.completions.create.assert_awaited_once()

    async def test_raises_when_no_provider_configured(self):
        chain = _build_chain(gemini=False, openai=False)
        with self.assertRaises(RuntimeError):
            await chain.chat_completion(openai_model="o4-mini", messages=[])

    async def test_gemini_error_propagates_when_no_openai_fallback(self):
        chain = _build_chain(gemini=True, openai=False, gemini_side_effect=RuntimeError("boom"))
        with self.assertRaises(RuntimeError):
            await chain.chat_completion(
                openai_model="o4-mini", messages=[], gemini_model="gemini-2.5-flash"
            )


class AIClientBoundsTests(unittest.TestCase):
    def test_the_openai_fallback_has_the_primary_timeout_and_retry_count(self):
        """NXT-001 4.5. Without explicit bounds the SDK default applies to the
        fallback: 600 s per attempt, so one stuck call held the request for
        many minutes after Gemini had already failed."""
        settings = ai_provider.settings
        with patch.object(settings, "GEMINI_API_KEY", "test-gemini-key"), \
                patch.object(settings, "OPENAI_API_KEY", "test-openai-key"):
            chain = AIProviderChain()

        for name, client in (("gemini", chain._gemini_compat), ("openai", chain._openai)):
            with self.subTest(client=name):
                self.assertEqual(settings.AI_PRIMARY_TIMEOUT_SECONDS, client.timeout)
                self.assertEqual(ai_provider.AI_CLIENT_MAX_RETRIES, client.max_retries)
        self.assertEqual(2, ai_provider.AI_CLIENT_MAX_RETRIES)


class ActiveGeminiModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_cache_returns_value_without_db(self):
        ai_provider.set_active_gemini_model_cache("gemini-3.6-flash")
        self.assertEqual(await ai_provider.get_active_gemini_model(), "gemini-3.6-flash")

    def test_every_offered_model_has_a_price(self):
        """An unpriced model is billed as $0, so the budget guard never trips.

        This is how a model swap goes wrong quietly: the calls succeed, the
        cost column reads zero, and nothing stops a runaway.
        """

        for model in GEMINI_MODEL_OPTIONS + [ai_provider.GEMINI_FAST_MODEL]:
            with self.subTest(model=model):
                self.assertIn(model, MODEL_PRICING_USD_PER_1M)

    def test_no_retired_model_is_offered(self):
        """The 2.5 family is gone.

        `gemini-2.5-flash-lite` and `gemini-2.5-pro` answer 404 "no longer
        available to new users", and `gemini-2.5-flash` answers 429 on every
        call. Offering one again would send every request to the OpenAI
        fallback without anyone noticing — which is exactly what happened.
        """

        offered = set(GEMINI_MODEL_OPTIONS) | {ai_provider.GEMINI_FAST_MODEL}
        retired = {m for m in offered if m.startswith("gemini-2.")}
        self.assertEqual(retired, set())

    def test_the_default_is_something_a_user_can_actually_be_given(self):
        self.assertIn(ai_provider._default_gemini_model(), GEMINI_MODEL_OPTIONS)

    def test_history_keeps_prices_for_models_no_longer_offered(self):
        """Old usage rows still name the retired models; dropping their price
        would rewrite past cost as zero."""

        for model in ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"):
            with self.subTest(model=model):
                self.assertIn(model, MODEL_PRICING_USD_PER_1M)


if __name__ == "__main__":
    unittest.main()
