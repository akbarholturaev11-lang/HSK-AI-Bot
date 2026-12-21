"""O14 palette invariants for the Admin PWA and its standalone consent UI."""
import re
from pathlib import Path

import pytest


ASSETS = Path(__file__).resolve().parents[1] / "app/static/admin-pwa"
PALETTE = {
    "bg": "#0B1424", "surface": "#111C30", "raised": "#16233A",
    "side": "#070E1B", "side-active": "#1A2A47", "line": "#22314D",
    "ink": "#E8EEF8", "muted": "#8A9AB5", "placeholder": "#7487A8",
    "accent": "#2F6BE8", "link": "#7AA7FF", "accent-soft": "#1B2D52",
    "focus": "#5B8DEF", "green": "#34C59A", "green-bg": "#0F2E2A",
    "amber": "#F0B45B", "amber-bg": "#33270F", "red": "#F2707F",
    "red-bg": "#3A1A22", "gray": "#9AA7BD", "gray-bg": "#1C2638",
    "on-accent": "#FFFFFF",
}
HEX_COLOR = re.compile(r"(?i)#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{4}|[0-9a-f]{3})(?![-\w])")
ROOT = re.compile(r":root\s*\{([^{}]*)\}")
TOKEN = re.compile(r"--([\w-]+)\s*:\s*([^;]+)")
ALIAS = re.compile(r"var\(--([-\w]+)\)")
STATUSES = ("green", "amber", "red", "gray")
DARK_SURFACES = ("bg", "surface", "raised", "side", "side-active", "accent-soft")
EDITOR_SURFACES = ("bg", "surface", "raised", "accent-soft")
TEXT_PAIRS = (
    *((name, background) for name in ("ink", "muted", "link") for background in DARK_SURFACES),
    ("placeholder", "surface"),
    ("on-accent", "accent"),
    *((name, f"{name}-bg") for name in STATUSES),
    *((name, background) for name in STATUSES for background in EDITOR_SURFACES),
)
CONTROL_PAIRS = (
    # O14 --line is a decorative rule, not an input/button boundary.
    *((name, background) for name in ("focus", "control-line") for background in DARK_SURFACES),
    *((name, background) for name in ("accent",) for background in ("bg", "surface", "raised")),
    ("placeholder", "surface"),  # Unselected chart bars are still data marks.
    ("link", "surface"),
)


def _source(file_name):
    return re.sub(r"/\*.*?\*/", "", (ASSETS / file_name).read_text(encoding="utf-8"), flags=re.S)


def _tokens(css):
    root = ROOT.search(css)
    assert root, "Missing root palette"
    return dict(TOKEN.findall(root[1]))


def _color(tokens, name):
    value = tokens[name]
    alias = ALIAS.fullmatch(value)
    if alias:
        return _color(tokens, alias[1])
    return value.upper()


def _luminance(color):
    assert re.fullmatch(r"#[0-9a-fA-F]{6}", color), color
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))


def _contrast(tokens, first, second):
    low, high = sorted(_luminance(_color(tokens, name)) for name in (first, second))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("file_name", ["styles.css", "mcp-consent.css"])
def test_o14_literals_are_central_and_never_select_a_light_theme(file_name):
    css = _source(file_name)
    assert len(ROOT.findall(css)) == 1
    assert HEX_COLOR.search(ROOT.sub("", css)) is None
    assert "--legacy-" not in css and "--paper:" not in css and "var(--paper)" not in css
    assert "color-scheme:dark" in css
    assert "color-scheme:light" not in css and "prefers-color-scheme" not in css


def test_primary_and_consent_palettes_agree_with_o14():
    tokens = _tokens(_source("styles.css"))
    assert {name: _color(tokens, name) for name in PALETTE} == PALETTE
    assert "shadow" in tokens
    consent = _tokens(_source("mcp-consent.css"))
    shared = {"bg", "surface", "raised", "side", "line", "ink", "muted", "accent",
              "on-accent", "link", "accent-soft", "focus", "control-line", "green", "green-bg"}
    assert {name: _color(consent, name) for name in shared} == {
        name: _color(tokens, name) for name in shared
    }


@pytest.mark.parametrize("foreground,background", TEXT_PAIRS)
def test_o14_text_pairs_meet_wcag_aa(foreground, background):
    tokens = _tokens(_source("styles.css"))
    assert _contrast(tokens, foreground, background) >= 4.5


@pytest.mark.parametrize("foreground,background", CONTROL_PAIRS)
def test_o14_functional_boundaries_and_chart_marks_meet_non_text_contrast(foreground, background):
    tokens = _tokens(_source("styles.css"))
    assert _contrast(tokens, foreground, background) >= 3


def test_o14_control_tokens_are_used_and_seal_stays_in_the_brand_palette():
    css = _source("styles.css")
    consent = _source("mcp-consent.css")
    assert re.search(r"button:focus-visible[^{}]*\{outline:3px solid var\(--focus\)", css)
    assert re.search(r"\.input\{[^{}]*border:1px solid var\(--control-line\)", css)
    assert re.search(r"\.select\{[^{}]*border:1px solid var\(--control-line\)", css)
    assert ".btn-muted{background:var(--surface);color:var(--ink)}" in consent
    assert ".btn-primary{background:var(--accent);color:var(--on-accent);" in consent
    app = (ASSETS / "app.js").read_text(encoding="utf-8")
    for token in ("seal-red-light", "seal-red-dark", "seal-gold-light", "seal-gold-dark"):
        assert f'stop-color="var(--{token})"' in app
        assert HEX_COLOR.fullmatch(_tokens(css)[token])
