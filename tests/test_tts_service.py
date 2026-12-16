"""Regression tests for Edge MP3 and Gemini TTS WAV failover."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import shutil
import subprocess
from io import BytesIO
import os
from pathlib import Path
import tempfile
import time
import unittest

import httpx
from unittest.mock import AsyncMock, patch
import wave

from app.services import tts_service as tts

FAKE_MP3 = b"ID3" + bytes(256)
FAKE_PCM = b"\x00\x01" * 400


class FakeGeminiResponse:
    def __init__(self, pcm=FAKE_PCM, mime="audio/L16;codec=pcm;rate=24000"):
        self.pcm = pcm
        self.mime = mime

    def raise_for_status(self):
        return None

    def json(self):
        return {
            "candidates": [{
                "content": {
                    "parts": [{
                        "inlineData": {
                            "mimeType": self.mime,
                            "data": base64.b64encode(self.pcm).decode("ascii"),
                        }
                    }]
                }
            }]
        }


class FakeHttpClient:
    def __init__(self, response=None):
        self.response = response or FakeGeminiResponse()
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, *, headers, json):
        self.calls.append((url, headers, json))
        return self.response


class TTSServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.variables = patch.dict(
            os.environ, {"HSK_TTS_CACHE_DIR": self.directory.name}, clear=False
        )
        self.variables.start()
        self.addCleanup(self.variables.stop)
        tts._locks.clear()
        tts._paid_times.clear()
        tts._edge_retry_at = 0
        tts._gemini_retry_at = 0

    async def test_rejects_non_chinese_and_oversized_text(self):
        for text in ("hello", "", "你" * 241):
            with self.subTest(text_length=len(text)):
                with self.assertRaises(ValueError):
                    await tts.synthesize_chinese_mp3(text)

    def test_nihao_fallback_mp3_contains_valid_cbr_audio_frames(self):
        # The pre-rendered Xiaoxiao asset now wins over this emergency
        # recording. Validate the credited legacy fallback by its own file.
        audio = Path(__file__).resolve().parents[1] / "app/static/audio/tts_fallback/nihao-cc-by-sa.mp3"
        self.assertTrue(audio.is_file())
        data = audio.read_bytes()
        self.assertGreater(len(data), 16000)
        self.assertEqual(0, len(data) % 192)
        # The original VBR/Xing headers were stripped before joining the
        # CC BY-SA Mandarin ni2 and hao3 recordings at 48 kHz / 64 kbit.
        for offset in range(0, len(data), 192):
            self.assertEqual(data[offset:offset + 4], b"\xff\xfb\x54\xc4")
        if shutil.which("ffprobe"):
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "stream=codec_name,sample_rate", "-of", "default=noprint_wrappers=1",
                 str(audio)],
                capture_output=True, text=True, timeout=8,
            )
            self.assertEqual(0, probe.returncode, probe.stderr)
            self.assertIn("codec_name=mp3", probe.stdout)
            self.assertIn("sample_rate=48000", probe.stdout)

    async def test_nihao_offline_pronunciation_never_calls_external_providers(self):
        # HSK 3.0 listening to 你好 returned 502 with Edge and Gemini down.
        bundled = tts._bundled_word_audio("你好", "-10%")
        self.assertIsNotNone(bundled)
        self.assertTrue(bundled.is_file())
        self.assertGreater(bundled.stat().st_size, 1024)
        with (
            patch.object(tts, "_edge", new=AsyncMock()) as edge,
            patch.object(tts, "_fallback", new=AsyncMock()) as gemini,
            patch.object(tts, "_public_mp3_fallback", new=AsyncMock()) as remote,
        ):
            result = await tts.synthesize_chinese_mp3("你好")
            self.assertEqual(bundled, result)
            self.assertEqual(".mp3", result.suffix)
            edge.assert_not_awaited()
            gemini.assert_not_awaited()
            remote.assert_not_awaited()
        self.assertIsNone(tts._bundled_word_audio("你好", "+10%"))

    async def test_edge_success_is_cached_as_mp3_without_gemini(self):
        async def edge(text, rate, path):
            Path(path).write_bytes(FAKE_MP3)

        with patch.object(tts, "_edge", new=AsyncMock(side_effect=edge)) as generate, \
             patch.object(tts, "_fallback", new=AsyncMock()) as gemini:
            first = await tts.synthesize_chinese_mp3("你好，世界")
            second = await tts.synthesize_chinese_mp3("你好，世界")
            self.assertEqual(".mp3", first.suffix)
            self.assertEqual(first, second)
            self.assertEqual(FAKE_MP3, first.read_bytes())
            generate.assert_awaited_once()
            gemini.assert_not_awaited()

    async def test_edge_403_falls_back_to_gemini_wav_and_caches_it(self):
        valid_wav = tts._wav_from_pcm(FAKE_PCM)
        with patch.object(tts, "_bundled_word_audio", return_value=None), \
             patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(return_value=valid_wav)) as gemini:
            first = await tts.synthesize_chinese_mp3("老师，再见！")
            second = await tts.synthesize_chinese_mp3("老师，再见！")
            self.assertEqual(".wav", first.suffix)
            self.assertEqual(first, second)
            self.assertTrue(first.read_bytes().startswith(b"RIFF"))
            gemini.assert_awaited_once_with("老师，再见！", "-10%")

    async def test_concurrent_same_phrase_has_only_one_paid_fallback(self):
        wav = tts._wav_from_pcm(FAKE_PCM)

        async def delayed_gemini(text, rate):
            await asyncio.sleep(0.02)
            return wav

        with patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(side_effect=delayed_gemini)) as gemini:
            files = await asyncio.gather(
                tts.synthesize_chinese_mp3("同学们，请听。"),
                tts.synthesize_chinese_mp3("同学们，请听。"),
            )
            self.assertEqual(files[0], files[1])
            gemini.assert_awaited_once()
            self.assertEqual(len(tts._locks), 0)

    async def test_edge_403_opens_circuit_for_other_phrases(self):
        class Edge403(Exception):
            status = 403

        class RefusedEdge:
            async def save(self, path):
                raise Edge403("403 Forbidden")

        with patch("edge_tts.Communicate", return_value=RefusedEdge()) as factory, \
             patch.object(tts, "_fallback", new=AsyncMock(
                 return_value=tts._wav_from_pcm(FAKE_PCM)
             )):
            await tts.synthesize_chinese_mp3("你好，世界")
            self.assertGreater(tts._edge_retry_at, time.monotonic())
            await tts.synthesize_chinese_mp3("下课了！")
            factory.assert_called_once()

    async def test_missing_two_providers_never_caches_an_error(self):
        with patch.object(tts, "_bundled_word_audio", return_value=None), \
             patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(
                 side_effect=tts.TTSUnavailable("gemini_no_key")
             )), \
             patch.object(tts, "_public_mp3_fallback", new=AsyncMock(
                 side_effect=tts.TTSUnavailable("licensed_word_recording_unavailable")
             )):
            with self.assertRaises(tts.TTSUnavailable):
                await tts.synthesize_chinese_mp3("谢谢你！")
            self.assertEqual([], list(Path(self.directory.name).glob("*.wav")))
            self.assertEqual([], list(Path(self.directory.name).glob("*.mp3")))

    async def test_gemini_uses_its_own_api_key_and_returns_playable_wav(self):
        fake = FakeHttpClient()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "gemini-test-token"}), \
             patch.object(tts.httpx, "AsyncClient", return_value=fake):
            wav_bytes = await tts._fallback("你好", "-10%")

        self.assertTrue(wav_bytes.startswith(b"RIFF"))
        with wave.open(BytesIO(wav_bytes), "rb") as wav:
            self.assertEqual(1, wav.getnchannels())
            self.assertEqual(2, wav.getsampwidth())
            self.assertEqual(24000, wav.getframerate())
            self.assertEqual(FAKE_PCM, wav.readframes(wav.getnframes()))
        self.assertEqual(1, len(fake.calls))
        url, headers, body = fake.calls[0]
        self.assertIn("gemini-2.5-flash-preview-tts", url)
        self.assertEqual("gemini-test-token", headers["x-goog-api-key"])
        self.assertEqual(["AUDIO"], body["generationConfig"]["responseModalities"])
        self.assertEqual("Kore", body["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"])
        self.assertNotIn("Authorization", headers)

    async def test_gemini_http_budget_is_enforced_before_second_request(self):
        fake = FakeHttpClient()
        with patch.dict(os.environ, {
            "GEMINI_API_KEY": "test-key",
            "HSK_TTS_GEMINI_MAX_HOURLY": "1",
        }), patch.object(tts.httpx, "AsyncClient", return_value=fake):
            self.assertTrue((await tts._fallback("你好", "-10%")).startswith(b"RIFF"))
            with self.assertRaises(tts.TTSUnavailable):
                await tts._fallback("再见", "-10%")
        self.assertEqual(1, len(fake.calls))

    async def test_old_mp3_cache_key_remains_usable_after_migration(self):
        old = Path(self.directory.name) / (tts._cache_key("谢谢你！", "-10%") + ".mp3")
        old.write_bytes(FAKE_MP3)
        with patch.object(tts, "_bundled_word_audio", return_value=None), \
             patch.object(tts, "_edge", new=AsyncMock()) as edge, \
             patch.object(tts, "_fallback", new=AsyncMock()) as gemini:
            self.assertEqual(old, await tts.synthesize_chinese_mp3("谢谢你！"))
            edge.assert_not_awaited()
            gemini.assert_not_awaited()

    async def test_bundled_word_is_instant_and_never_calls_external_tts(self):
        # This is the word visible on the learner's first-card screenshot.
        with patch.object(tts, "_edge", new=AsyncMock()) as edge, \
             patch.object(tts, "_fallback", new=AsyncMock()) as gemini:
            path = await tts.synthesize_chinese_mp3("谢谢")
            self.assertTrue(path.is_file())
            self.assertEqual(".mp3", path.suffix)
            self.assertGreater(path.stat().st_size, 128)
            self.assertIn("offline_audio/words", path.as_posix())
            edge.assert_not_awaited()
            gemini.assert_not_awaited()

    async def test_nondefault_rate_does_not_reuse_bundled_default_audio(self):
        self.assertIsNone(tts._bundled_word_audio("谢谢", "+10%"))

    async def test_gemini_invalid_audio_is_rejected(self):
        fake = FakeHttpClient(FakeGeminiResponse(pcm=b"broken", mime="audio/L16;rate=24000"))
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
             patch.object(tts.httpx, "AsyncClient", return_value=fake):
            with self.assertRaises(tts.TTSUnavailable):
                await tts._fallback("你好", "-10%")

    async def test_gemini_429_opens_circuit_and_skips_repeated_paid_requests(self):
        response = httpx.Response(
            429,
            headers={"Retry-After": "120"},
            request=httpx.Request("POST", "https://example.test/tts"),
        )
        fake = FakeHttpClient(response=response)
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
             patch.object(tts.httpx, "AsyncClient", return_value=fake):
            with self.assertRaises(httpx.HTTPStatusError):
                await tts._fallback("请坐", "-10%")
            self.assertGreaterEqual(tts._gemini_retry_at - time.monotonic(), 110)
            with self.assertRaisesRegex(tts.TTSUnavailable, "gemini_cooling_down"):
                await tts._fallback("再见", "-10%")
        self.assertEqual(1, len(fake.calls))

    async def test_gemini_503_trips_circuit_but_other_errors_do_not(self):
        for status in (503, 400):
            with self.subTest(status=status):
                tts._gemini_retry_at = 0
                response = httpx.Response(
                    status,
                    request=httpx.Request("POST", "https://example.test/tts"),
                )
                fake = FakeHttpClient(response=response)
                with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                     patch.object(tts.httpx, "AsyncClient", return_value=fake):
                    with self.assertRaises(httpx.HTTPStatusError):
                        await tts._fallback("请坐", "-10%")
                self.assertEqual(status == 503, tts._gemini_retry_at > time.monotonic())

    def test_retry_after_is_bounded_and_invalid_values_are_safe(self):
        for raw, low, high in (("1", 29, 31), ("999999", 119, 121),
                               ("600", 599, 601), ("broken", 119, 121)):
            with self.subTest(retry_after=raw):
                response = httpx.Response(429, headers={"Retry-After": raw})
                delay = tts._gemini_retry_delay(response)
                self.assertGreaterEqual(delay, low)
                self.assertLessEqual(delay, high)

    async def test_cached_audio_remains_available_while_gemini_is_cooling_down(self):
        phrase = "谢谢你！"
        cached = Path(self.directory.name) / (tts._cache_key(phrase, "-10%") + ".mp3")
        cached.write_bytes(FAKE_MP3)
        tts._gemini_retry_at = time.monotonic() + 500
        with patch.object(tts, "_bundled_word_audio", return_value=None), \
             patch.object(tts, "_edge", new=AsyncMock()) as edge, \
             patch.object(tts, "_fallback", new=AsyncMock()) as gemini:
            self.assertEqual(cached, await tts.synthesize_chinese_mp3(phrase))
            edge.assert_not_awaited()
            gemini.assert_not_awaited()


    async def test_other_word_uses_licensed_mp3_when_both_tts_providers_fail(self):
        with patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(
                 side_effect=tts.TTSUnavailable("gemini_cooling_down")
             )), \
             patch.object(tts, "_public_mp3_fallback", new=AsyncMock(
                 return_value=FAKE_MP3
             )) as recording:
            first = await tts.synthesize_chinese_mp3("晚上好")
            second = await tts.synthesize_chinese_mp3("晚上好")
            self.assertEqual(first, second)
            self.assertEqual(".mp3", first.suffix)
            self.assertEqual(FAKE_MP3, first.read_bytes())
            recording.assert_awaited_once_with("晚上好", "-10%")

    async def test_licensed_recording_is_not_used_when_gemini_works(self):
        with patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(
                 return_value=tts._wav_from_pcm(FAKE_PCM)
             )), \
             patch.object(tts, "_public_mp3_fallback", new=AsyncMock()) as recording:
            result = await tts.synthesize_chinese_mp3("晚上好")
            self.assertEqual(".wav", result.suffix)
            recording.assert_not_awaited()

    def test_licensed_urls_only_allow_public_isolated_chinese_words(self):
        links = tts._public_mp3_urls("你好", "-10%")
        self.assertEqual(2, len(links))
        self.assertIn("wikimedia.org", links[0])
        self.assertIn("hugolpz/audio-cmn", links[1])
        self.assertEqual(links, tts._public_mp3_urls("你好！", "-10%"))
        for text, rate in (
            ("", "-10%"), ("hello", "-10%"),
            ("你好，世界", "-10%"), ("你好" * 10, "-10%"),
            ("你好", "+10%"), ("你好/../../etc/passwd", "-10%"),
        ):
            with self.subTest(text=text, rate=rate):
                self.assertEqual((), tts._public_mp3_urls(text, rate))

    async def test_licensed_source_rejects_error_pages_and_bad_audio(self):
        class PublicResponse:
            def __init__(self, status, content):
                self.status_code, self.content = status, content

        class FakePublicClient:
            def __init__(self, *args, **kwargs):
                self.responses = [
                    PublicResponse(404, b"missing"),
                    PublicResponse(200, b"<html>not audio</html>"),
                ]
                self.urls = []

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, **kwargs):
                self.urls.append(url)
                return self.responses.pop(0)

        with patch.object(tts.httpx, "AsyncClient", FakePublicClient):
            with self.assertRaisesRegex(tts.TTSUnavailable, "licensed_word_recording_unavailable"):
                await tts._public_mp3_fallback("你好", "-10%")

    async def test_licensed_source_can_return_verified_mp3(self):
        class FakePublicClient:
            def __init__(self, *args, **kwargs):
                self.seen = []

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, **kwargs):
                self.seen.append(url)
                return type("Response", (), {
                    "status_code": 200, "content": FAKE_MP3
                })()

        with patch.object(tts.httpx, "AsyncClient", FakePublicClient):
            self.assertEqual(FAKE_MP3, await tts._public_mp3_fallback("你好", "-10%"))

    async def test_no_word_recording_does_not_poison_cache(self):
        with patch.object(tts, "_edge", new=AsyncMock(side_effect=RuntimeError("403"))), \
             patch.object(tts, "_fallback", new=AsyncMock(
                 side_effect=tts.TTSUnavailable("gemini_cooling_down")
             )), \
             patch.object(tts, "_public_mp3_fallback", new=AsyncMock(
                 side_effect=tts.TTSUnavailable("licensed_word_recording_unavailable")
             )):
            with self.assertRaises(tts.TTSUnavailable):
                await tts.synthesize_chinese_mp3("同学好")
        self.assertEqual([], list(Path(self.directory.name).glob("*.mp3")))
        self.assertEqual([], list(Path(self.directory.name).glob("*.wav")))

    async def test_speakers_are_allowlisted_and_do_not_borrow_legacy_or_each_other(self):
        text = "谢谢"
        old_key = hashlib.sha1(f"zh-CN-XiaoxiaoNeural|-10%|{text}".encode()).hexdigest()
        self.assertEqual(old_key, tts._cache_key(text, tts.RATE))
        calls = []
        async def edge(text, rate, path, *, speaker):
            calls.append(speaker)
            Path(path).write_bytes(FAKE_MP3)
        with patch.object(tts, "_preset_cache_dir", return_value=Path(self.directory.name)), \
             patch.object(tts, "_edge", side_effect=edge), \
             patch.object(tts, "_bundled_word_audio") as bundled:
            a = await tts.synthesize_chinese_mp3(text, speaker="A")
            b = await tts.synthesize_chinese_mp3(text, speaker="B")
            self.assertNotEqual(a, b)
            self.assertNotEqual(old_key, a.stem)
            self.assertEqual(a, await tts.synthesize_chinese_mp3(text, speaker="A"))
            self.assertEqual(["A", "B"], calls)
            bundled.assert_not_called()
            for value in ("", "a", "zh-CN-YunxiNeural", "../../bad", 1, []):
                with self.subTest(speaker=value), self.assertRaises(ValueError):
                    await tts.synthesize_chinese_mp3(text, speaker=value)

    async def test_provider_voices_match_both_presets(self):
        class Edge:
            async def save(self, path):
                Path(path).write_bytes(FAKE_MP3)
        fake = FakeHttpClient()
        with patch("edge_tts.Communicate", return_value=Edge()) as factory, \
             patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-only"}), \
             patch.object(tts.httpx, "AsyncClient", return_value=fake):
            for speaker, edge_voice, gemini_voice in (
                ("A", "zh-CN-XiaoxiaoNeural", "Kore"), ("B", "zh-CN-YunxiNeural", "Puck"),
            ):
                await tts._edge("请坐。", tts.RATE, Path(self.directory.name) / speaker, speaker=speaker)
                self.assertEqual(edge_voice, factory.call_args.args[1])
                wav = await tts._fallback("请坐。", tts.RATE, speaker=speaker)
                tts._validate_preset_wav(wav)
                self.assertEqual(gemini_voice, fake.calls[-1][2]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"])

    async def test_preset_failures_never_cache_silence_or_borrow_unlabelled_recordings(self):
        silent = tts._wav_from_pcm(bytes(800))
        for data in (silent, b"not audio" * 50, b"x" * (1024 * 1024 + 1)):
            with self.subTest(length=len(data)), \
                 patch.object(tts, "_preset_cache_dir", return_value=Path(self.directory.name)), \
                 patch.object(tts, "_edge", side_effect=RuntimeError("network")), \
                 patch.object(tts, "_fallback", return_value=data), \
                 patch.object(tts, "_public_mp3_fallback") as recording:
                with self.assertRaises(tts.TTSUnavailable):
                    await tts.synthesize_chinese_mp3("你好", speaker="B")
                recording.assert_not_called()
                self.assertEqual([], list(Path(self.directory.name).iterdir()))

    async def test_preparation_is_readiness_gated_bounded_and_dedupes_by_speaker(self):
        async def generate(text, rate, *, speaker, background):
            self.assertTrue(background)
            if text == "失败":
                raise tts.TTSUnavailable("quota")
            return Path(self.directory.name) / speaker
        lines = [("A", "你好"), ("A", "你好"), ("B", "你好"), ("A", "失败"), ("A", "再见")]
        with patch.object(tts, "_synthesize", side_effect=generate) as synth:
            self.assertEqual({}, await tts.prepare_upcoming_lines(lines))
            self.assertEqual({}, await tts.prepare_upcoming_lines(lines, first_card_ready=1))
            synth.assert_not_called()
            ready = await tts.prepare_upcoming_lines(lines, first_card_ready=True)
            self.assertEqual({("A", "你好"), ("B", "你好")}, set(ready))
            self.assertEqual(3, synth.await_count)
            synth.reset_mock()
            inspected = []
            def repeated():
                for n in range(100):
                    inspected.append(n)
                    yield ("A", "你好")
            await tts.prepare_upcoming_lines(repeated(), first_card_ready=True)
            self.assertEqual(8, len(inspected))
            synth.assert_awaited_once()
        self.assertFalse(tts._preparation_tasks)

    async def test_foreground_cancels_only_preparation_child_and_releases_provider_slot(self):
        entered, released, forever = asyncio.Event(), asyncio.Event(), asyncio.Event()
        gate = asyncio.Semaphore(1)
        async def edge(text, rate, path, **kwargs):
            async with gate:
                if text == "后台":
                    entered.set()
                    try:
                        await forever.wait()
                    finally:
                        released.set()
                Path(path).write_bytes(FAKE_MP3)
        with patch.object(tts, "_preset_cache_dir", return_value=Path(self.directory.name)), \
             patch.object(tts, "_bundled_word_audio", return_value=None), \
             patch.object(tts, "_edge", side_effect=edge):
            preparation = asyncio.create_task(tts.prepare_upcoming_lines([("A", "后台")], first_card_ready=True))
            await asyncio.wait_for(entered.wait(), 1)
            self.assertEqual({}, await tts.prepare_upcoming_lines([("B", "后台")], first_card_ready=True))
            result = await asyncio.wait_for(tts.synthesize_chinese_mp3("前台"), 1)
            self.assertTrue(result.is_file())
            self.assertTrue(released.is_set())
            self.assertEqual({}, await preparation)
        self.assertFalse(tts._preparation_tasks)
        self.assertEqual([], list(Path(self.directory.name).glob("*.tmp")))

    async def test_caller_cancellation_propagates_and_removes_partial_audio(self):
        entered = asyncio.Event()
        async def edge(text, rate, path, **kwargs):
            Path(path).write_bytes(b"partial")
            entered.set()
            await asyncio.Event().wait()
        with patch.object(tts, "_preset_cache_dir", return_value=Path(self.directory.name)), \
             patch.object(tts, "_edge", side_effect=edge):
            task = asyncio.create_task(tts.prepare_upcoming_lines([("B", "你好")], first_card_ready=True))
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertFalse(tts._preparation_tasks)
        self.assertEqual([], list(Path(self.directory.name).iterdir()))

    async def test_corrupt_preset_cache_is_not_replayed(self):
        folder = Path(self.directory.name)
        bad = folder / (tts._cache_key("你好", tts.RATE, "B") + ".mp3")
        bad.write_bytes(b"not playable" * 100)
        good_wav = tts._wav_from_pcm(FAKE_PCM)
        with patch.object(tts, "_preset_cache_dir", return_value=folder), \
             patch.object(tts, "_edge", side_effect=RuntimeError("network")), \
             patch.object(tts, "_fallback", return_value=good_wav) as generate:
            path = await tts.synthesize_chinese_mp3("你好", speaker="B")
            self.assertEqual(".wav", path.suffix)
            self.assertEqual(path, await tts.synthesize_chinese_mp3("你好", speaker="B"))
            generate.assert_awaited_once()

    async def test_warm_legacy_word_does_not_cancel_useful_preparation(self):
        entered, finish = asyncio.Event(), asyncio.Event()
        async def edge(text, rate, path, **kwargs):
            entered.set()
            await finish.wait()
            Path(path).write_bytes(FAKE_MP3)
        with patch.object(tts, "_preset_cache_dir", return_value=Path(self.directory.name)), \
             patch.object(tts, "_edge", side_effect=edge):
            task = asyncio.create_task(tts.prepare_upcoming_lines([("A", "后台")], first_card_ready=True))
            await asyncio.wait_for(entered.wait(), 1)
            self.assertTrue((await tts.synthesize_chinese_mp3("你好")).is_file())
            self.assertFalse(task.done())
            finish.set()
            self.assertEqual({("A", "后台")}, set(await task))

    async def test_provider_error_never_logs_private_line_or_provider_message(self):
        class Error(Exception):
            message = "private-line-in-provider-error"
        class FailedEdge:
            async def save(self, path):
                raise Error()
        with patch("edge_tts.Communicate", return_value=FailedEdge()), \
             self.assertLogs(tts.log, level="WARNING") as logs:
            with self.assertRaises(Error):
                await tts._edge("私密内容", tts.RATE, Path(self.directory.name) / "temp", speaker="B")
        self.assertNotIn("私密内容", str(logs.output))
        self.assertNotIn(Error.message, str(logs.output))


if __name__ == "__main__":
    unittest.main()
