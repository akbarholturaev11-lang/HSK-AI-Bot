"""Load provider SDKs ahead of first use, off the event loop (NXT-017).

Production evidence (2026-12-14 13:35 UTC): the loop watchdog logged a 1.2 s
stall whose stack was the module body of ``google/genai/types.py``, imported
lazily inside the first voice request. The lifespan runs this function in a
worker thread at startup, so requests find the SDK in ``sys.modules``. The
lazy imports at the call sites stay the fallback, unchanged.
"""
import importlib
import logging

logger = logging.getLogger(__name__)


def preload_provider_sdk() -> bool:
    """Import the Gemini SDK; return False (and keep the lazy path) on failure."""
    try:
        importlib.import_module("google.genai.types")  # loads google.genai too
    except Exception:
        logger.warning("Gemini SDK preload unavailable; first use imports it lazily")
        return False
    return True
