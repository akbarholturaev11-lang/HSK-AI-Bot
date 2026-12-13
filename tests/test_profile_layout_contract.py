"""UI contract for restored ranking title and compact profile identity (Mini App / Android)."""
from pathlib import Path

WEB = Path("app/static/course-v3.html").read_text(encoding="utf-8")
ANDROID = Path("android/app/src/main/java/com/pomp/hskai/feature/profile/ProfileScreen.kt").read_text(encoding="utf-8")
RATING = Path("android/app/src/main/java/com/pomp/hskai/feature/rating/RatingScreen.kt").read_text(encoding="utf-8")
PROFILE_DIR = Path("android/app/src/main/java/com/pomp/hskai/feature/profile")
# 2026-12-07 (task 3.4): Android dropped the rings too; the words block took their place.
WORDS = (PROFILE_DIR / "ProfileLearningWords.kt").read_text(encoding="utf-8")


def test_ranking_has_header_in_both_apps():
    assert 'class="section-title rating-title"' in WEB
    # Android labels were centralized into generated i18n resources (313b7bc6).
    assert "R.string.hsk_common_navigation_rating" in RATING


def test_single_display_name_and_subscription_badge_after_avatar():
    profile = WEB.split("function renderProfile(){", 1)[1].split("/* ---------- sales_value_v1", 1)[0]
    assert '<strong class="profile-display-name">' in profile
    assert profile.count("profile-access-badge") == 1
    assert 'class="pun"' not in profile
    assert "text = stringResource(R.string.hsk_common_navigation_profile)" in ANDROID
    hero = ANDROID.split("private fun ProfileHero(", 1)[1].split("\n@OptIn", 1)[0]
    assert hero.count("AccessPill(") == 1
    assert hero.index('testTag("profile-edit-avatar")') < hero.index("Text(nickname") < hero.index("AccessPill(")
    assert 'text = "@$username"' not in hero



def test_paid_pro_status_is_inline_without_brown_card_in_both_apps():
    # A paid learner still sees the crown and "Pro", but not an oversized tile.
    assert ".profile-access-badge.pro{background:transparent" in WEB
    assert ".profile-access-badge.pro .ti-crown" in WEB
    # PR #284: the PWA also styles server TEMP_ACCESS as active (clock icon),
    # never as paid Pro; Mini App has no map-state branch so it is unchanged.
    assert "profile-access-badge'+(paid||trialActive||temporaryActive?' pro':'')" in WEB
    # 2026-12-07: the same entitlement read lives in profileAccess() so Profile can re-render when it changes.
    assert 'temporaryActive:hasMapState&&mapState==="TEMP_ACCESS"' in WEB
    assert 'return {paid:hasMapState?mapState==="PRO_ACTIVE":' in WEB
    assert "background:linear-gradient(115deg,#2b2018,#684124)" not in WEB

    pill = ANDROID.split("private fun AccessPill(", 1)[1].split(
        "private fun LevelLeaguePill(", 1
    )[0]
    assert "color = if (active) Color.Transparent else PompColors.PaperRaised" in pill
    assert "border = if (active) null else BorderStroke" in pill
    assert "if (isPaid) HskProCrownBadge(size = 15.dp)" in pill
    assert 'isPaid -> "Pro"' in pill
    assert "Color(0xFF3C2B1C)" not in pill


def test_accuracy_compact_and_profile_surfaces_soft():
    # Owner (2026-12-07): the web Profile no longer shows the accuracy rings (the words block replaced them).
    assert "function profileAccuracyHtml(" not in WEB
    assert "profile-accuracy" not in WEB
    assert not (PROFILE_DIR / "ProfileAccuracyRings.kt").exists()
    assert "ProfileAccuracyRings(" not in ANDROID
    assert "profile_accuracy_note" not in WORDS
    assert "profile_accuracy_count" not in WORDS
    assert "color = PompColors.PaperRaised" in WORDS
    assert "Brush.linearGradient(listOf(PompColors.JadeSoft, PompColors.PaperRaised, PompColors.GoldSoft" in WORDS
    assert "profile-hero-content" in WEB
