"""NXT-017: the Gemini SDK is loaded off the event loop before its first use.

Production evidence (2026-12-14 13:35 UTC): the loop watchdog logged a 1.2 s
stall whose stack was the module body of ``google/genai/types.py``, imported
lazily inside a request. Startup now imports it in a worker thread.
"""
import ast
import asyncio
import contextlib
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.services import provider_sdk_preload
from app.services.smart_reminder_runtime import build_rules_runtime, registered_runtime


class PreloadFunctionTests(unittest.TestCase):
    def test_preload_imports_the_sdk(self):
        self.assertTrue(provider_sdk_preload.preload_provider_sdk())
        self.assertIn("google.genai.types", sys.modules)

    def test_unavailable_sdk_keeps_the_lazy_fallback_and_says_so(self):
        with patch.dict(sys.modules, {"google.genai": None, "google.genai.types": None}), \
                self.assertLogs(provider_sdk_preload.logger, "WARNING") as logs:
            self.assertFalse(provider_sdk_preload.preload_provider_sdk())
        self.assertIn("Gemini SDK preload unavailable", logs.output[0])


class LifespanPreloadTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, enabled):
        source = Path(__file__).resolve().parents[1] / "app/main.py"
        node = next(n for n in ast.parse(source.read_text()).body
                    if isinstance(n, ast.AsyncFunctionDef) and n.name == "lifespan")
        loop_thread = threading.get_ident()
        ran_on = []
        done = threading.Event()

        def preload():
            ran_on.append(threading.get_ident())
            done.set()
            return True

        async def block(*args):
            await asyncio.Event().wait()

        settings = SimpleNamespace(SMART_REMINDER_SHADOW_ENABLED=False, SMART_REMINDER_ANALYSIS_ENABLED=False,
                                   ADMIN_PWA_ENABLED=False, ADMIN_PWA_PUSH_ENABLED=False)
        if enabled is not Ellipsis:
            settings.PROVIDER_SDK_PRELOAD_ENABLED = enabled
        namespace = {"asynccontextmanager": contextlib.asynccontextmanager, "FastAPI": object,
            "registered_runtime": registered_runtime, "build_rules_runtime": build_rules_runtime,
            "asyncio": asyncio, "contextlib": contextlib, "init_db": AsyncMock(), "_seed_lessons": block,
            "dp": SimpleNamespace(start_polling=block), "bot": SimpleNamespace(session=SimpleNamespace(close=AsyncMock())),
            "_background_scheduler": block, "_desktop_auth_retention_scheduler": block,
            "settings": settings, "async_session_maker": Mock(),
            "preload_provider_sdk": preload, "sender_config": lambda settings: None,
            "learner_pwa_sender_config": lambda settings: None,
            "dispatch_learner_pwa_push_batch": AsyncMock(return_value={"claimed": 0}),
            "_study_ai_tasks": set(), "admin_pwa_due_campaigns": SimpleNamespace(close=AsyncMock()),
            "engine": SimpleNamespace(dispose=AsyncMock())}
        for name in ("statistics", "analytics", "feedback"):
            namespace["admin_pwa_" + name + "_reader"] = SimpleNamespace(aclose=AsyncMock())
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), namespace)
        async with namespace["lifespan"](object()):
            if enabled is True:
                self.assertTrue(await asyncio.to_thread(done.wait, 2))
            else:
                await asyncio.sleep(0.05)
        return ran_on, loop_thread

    async def test_startup_preloads_in_a_worker_thread_not_on_the_loop(self):
        ran_on, loop_thread = await self.exercise(True)
        self.assertEqual(len(ran_on), 1)
        self.assertNotEqual(ran_on[0], loop_thread)

    async def test_default_is_on(self):
        from app.config import Settings
        self.assertIs(Settings.model_fields["PROVIDER_SDK_PRELOAD_ENABLED"].default, True)

    async def test_kill_switch_and_nonboolean_values_skip_the_preload(self):
        for value in (False, None, 1, "true", Ellipsis):
            with self.subTest(value=value):
                ran_on, _ = await self.exercise(value)
                self.assertEqual(ran_on, [])


if __name__ == "__main__":
    unittest.main()
