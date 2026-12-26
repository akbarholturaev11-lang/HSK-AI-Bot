from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field, field_validator
from typing import List, Literal


class Settings(BaseSettings):
    ANDROID_ASSISTANT_ENABLED: bool = True
    # Live voice supports free/paid billing and requires an explicit user allowlist;
    # the allowlist value "*" is the deliberate all-user rollout switch.
    ANDROID_VOICE_LIVE_ENABLED: bool = False
    ANDROID_VOICE_LIVE_ALLOWED_USERS: str = ""
    ANDROID_VOICE_LIVE_MODEL: str = "gemini-3.8-live"
    ANDROID_VOICE_LIVE_MAX_SECONDS: int = 180
    ANDROID_VOICE_LIVE_SESSION_BUDGET_USD: float = 0.15
    # Qwen as the Live voice for the learners listed here ("" = nobody, ids, or
    # "*"); everyone else keeps ANDROID_VOICE_LIVE_MODEL. Off by default.
    QWEN_API_KEY: str = ""
    QWEN_REALTIME_URL: str = ""
    QWEN_LIVE_MODEL: str = "qwen-audio-3.1-realtime-flash"
    QWEN_LIVE_ALLOWED_USERS: str = ""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    BOT_TOKEN: str = ""
    OPENAI_API_KEY: str = ""

    # Gemini (asosiy AI provayder). GEMINI_API_KEY bo'lsa Gemini ishlaydi,
    # bo'lmasa yoki xato bersa OpenAI zaxira sifatida ishga tushadi.
    GEMINI_API_KEY: str = ""
    # Owner uses the free API tier. Set paid when the Google project is upgraded.
    GEMINI_BILLING_TIER: Literal["free", "paid"] = "free"
    # Admin panel model tanlamagan bo'lsa ishlatiladigan standart Gemini modeli.
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Gemini'ning OpenAI-mos endpointi (matn/vision/JSON shu orqali ketadi).
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    # Gemini osilib qolsa OpenAI'ga tez o'tish uchun so'rov timeouti (soniya).
    AI_PRIMARY_TIMEOUT_SECONDS: float = 30.0

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/telegram_chinese_bot"
    # Keep the Railway Postgres pool bounded while still allowing short bursts.
    # These are deliberately configurable because the database plan may expose
    # a different limit.
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 3
    DB_POOL_TIMEOUT_SECONDS: int = 10
    DB_POOL_RECYCLE_SECONDS: int = 300
    DB_CONNECT_TIMEOUT_SECONDS: int = 10
    DB_COMMAND_TIMEOUT_SECONDS: int = 30
    REDIS_URL: str = "redis://localhost:6379/0"

    ADMIN_IDS: str = "7965751363"
    FEEDBACK_NOTIFY_CHAT_IDS: str = "-1004311413349"
    PAYMENT_DETAILS: str = ""
    # lava.top automated Pro subscriptions (second checkout path).
    # LAVA_ENABLED gates only NEW sales; webhooks/reconciliation for already
    # created contracts keep working while a webhook secret is configured.
    LAVA_ENABLED: bool = False
    LAVA_API_KEY: str = ""
    LAVA_WEBHOOK_SECRET: str = ""
    LAVA_API_BASE: str = "https://gate.lava.top"
    # Emergency stop: webhooks are stored durably as queued but not applied.
    LAVA_PROCESSING_PAUSED: bool = False
    # Optional comma-separated defense-in-depth allowlist (lava: 158.160.60.174).
    LAVA_WEBHOOK_ALLOWED_IPS: str = ""
    LAVA_RECONCILE_ENABLED: bool = True
    BOT_USERNAME: str = ""
    # Canonical HTTPS origin; blank derives origin from MINI_APP_BASE_URL.
    PUBLIC_SITE_URL: str = ""
    GOOGLE_SITE_VERIFICATION: str = ""
    BING_SITE_VERIFICATION: str = ""
    INDEXNOW_KEY: str = ""
    # Kunlik bepul limit o'quvchining MAHALLIY vaqti bilan qaysi soatda
    # yangilanadi. Default 0 — mahalliy yarim tun.
    COURSE_DAILY_RESET_HOUR_LOCAL: int = 0
    MINI_APP_BASE_URL: str = "https://telegram-chinese-bot-production.up.railway.app/course-v3.html"
    # Dedicated learner browser OAuth; launch only after iPhone/login security QA.
    PWA_AUTH_ENABLED: bool = False
    # Disabled by default until iPhone Safari, OAuth and analytics release gates pass.
    # When enabled, only anonymous /iphone-pwa navigation enters the public Li shell.
    PWA_LI_ONBOARDING_ENTRY_ENABLED: bool = False
    # Independent native rollout; a PWA release must not activate Android.
    ANDROID_LI_ONBOARDING_ENABLED: bool = False
    # Home presence: the Android launcher icon follows the learner's day only for
    # an explicit allowlist of internal user ids ("*" is the all-user switch)
    # until a live launcher pass on each device family approves the variants.
    ANDROID_DYNAMIC_APP_ICON_ENABLED: bool = False
    ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS: str = ""
    # Streak countdown on Android: the evening reminder card and the widgets'
    # last hour, for an explicit allowlist of internal user ids ("*" is everyone).
    ANDROID_STREAK_COUNTDOWN_ENABLED: bool = False
    ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS: str = ""
    PWA_VOICE_LIVE_ENABLED: bool = False
    # Learner iPhone Web Push stays independently disabled until explicit QA/release gates pass.
    PWA_PUSH_ENABLED: bool = False
    PWA_PUSH_SEND_ENABLED: bool = False
    PWA_PUSH_VAPID_PUBLIC_KEY: str = ""
    PWA_PUSH_VAPID_PRIVATE_KEY: str = ""
    PWA_PUSH_VAPID_SUBJECT: str = ""
    PWA_PUSH_STORAGE_KEY: str = ""

    # Desktop release controls. Downloads remain hidden unless the flag is on
    # and at least one real, clean-machine-tested HTTPS artifact URL is set.
    DESKTOP_DOWNLOADS_ENABLED: bool = False
    DESKTOP_DOWNLOAD_BASE_URL: str = ""
    DESKTOP_MAC_DOWNLOAD_URL: str = ""
    DESKTOP_WINDOWS_DOWNLOAD_URL: str = ""
    DESKTOP_MAC_VERSION: str = ""
    DESKTOP_WINDOWS_VERSION: str = ""
    # Stable R2 latest.json URL. When set, one validated manifest supplies all
    # installer/updater URLs, signatures, versions and notes automatically.
    DESKTOP_RELEASE_MANIFEST_URL: str = ""
    DESKTOP_RELEASE_MANIFEST_CACHE_TTL_SECONDS: int = 60
    DESKTOP_RELEASE_MANIFEST_TIMEOUT_SECONDS: float = 5.0
    DESKTOP_RELEASE_MANIFEST_MAX_BYTES: int = 65536
    # Tauri updater metadata is public but remains disabled until signed release
    # archives and their detached signatures are published.
    DESKTOP_UPDATES_ENABLED: bool = False
    DESKTOP_MAC_UPDATER_URL: str = ""
    DESKTOP_MAC_UPDATER_SIGNATURE: str = ""
    DESKTOP_MAC_UPDATER_NOTES: str = ""
    DESKTOP_WINDOWS_UPDATER_URL: str = ""
    DESKTOP_WINDOWS_UPDATER_SIGNATURE: str = ""
    DESKTOP_WINDOWS_UPDATER_NOTES: str = ""
    # The Android release manifest is the same idea as the desktop one: the
    # release workflow writes it, the server reads it, and nobody pastes a
    # link per release. Blank keeps the manual bot-panel flow, which is what
    # ran before this existed and still works.
    ANDROID_RELEASE_MANIFEST_URL: str = ""
    ANDROID_RELEASE_MANIFEST_CACHE_TTL_SECONDS: int = 60
    ANDROID_RELEASE_MANIFEST_TIMEOUT_SECONDS: float = 5.0
    ANDROID_RELEASE_MANIFEST_MAX_BYTES: int = 16384
    DESKTOP_DOWNLOAD_RATE_LIMIT_COUNT: int = 3
    DESKTOP_DOWNLOAD_RATE_LIMIT_WINDOW_SECONDS: int = 900
    # Opaque request tokens only attribute the installer funnel. They remain
    # reusable for normal browser retries, but stop resolving after this TTL.
    DESKTOP_DOWNLOAD_REQUEST_TOKEN_TTL_SECONDS: int = 86400
    DESKTOP_DOWNLOAD_AUTH_MAX_AGE_SECONDS: int = 86400
    # Native desktop auth fails closed without a private 32+ character secret.
    DESKTOP_AUTH_SIGNING_SECRET: str = ""
    DESKTOP_AUTH_LINK_TTL_SECONDS: int = 600
    DESKTOP_AUTH_LINK_GLOBAL_RATE_LIMIT_COUNT: int = 120
    DESKTOP_AUTH_LINK_GLOBAL_RATE_LIMIT_WINDOW_SECONDS: int = 60
    DESKTOP_AUTH_ACCESS_TTL_SECONDS: int = 900
    DESKTOP_AUTH_REFRESH_TTL_DAYS: int = 30
    # Expired/revoked native auth rows are retained briefly for incident review,
    # then removed by the background retention job.
    DESKTOP_AUTH_RECORD_RETENTION_DAYS: int = 30
    ADMIN_MINIAPP_AUTH_MAX_AGE_SECONDS: int = 86400
    # Separate browser Admin PWA stays disabled until Google/TG + passkey auth exists.
    ADMIN_PWA_ENABLED: bool = False
    # Independent P3 customer issuer. No P7/admin/learner credential reuse.
    SHOP_CUSTOMER_AUTH_ENABLED: bool = False
    SHOP_CUSTOMER_AUTH_LOCAL_DEV: bool = False
    SHOP_CUSTOMER_ISSUER: str = ""
    SHOP_CUSTOMER_CLIENT_ID: str = ""
    SHOP_CUSTOMER_AUDIENCE: str = ""
    SHOP_CUSTOMER_REDIRECTS: list[str] = []
    SHOP_CUSTOMER_LOCAL_URLS: list[str] = []
    SHOP_CUSTOMER_CLIENT_CREDENTIAL: str = ""
    SHOP_CUSTOMER_SIGNING_KEY: str = ""
    SHOP_CUSTOMER_SIGNING_KID: str = ""
    # Enable independent canonical login only after separate owner approval.
    ADMIN_PWA_CANONICAL_OWNER_ENABLED: bool = False
    # Transitional only; this never overrides existing owner-authority history.
    ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED: bool = True
    # UIUX-007 personal review questions inside ordinary lessons. Off = every
    # client runs the original lesson (instant rollback, no client release).
    COURSE_ADAPTIVE_ENABLED: bool = False
    # Stable user-id bucket (0-100) that receives plans while enabled.
    COURSE_ADAPTIVE_ROLLOUT_PERCENT: int = 100
    # Comma-separated canonical user IDs that always receive plans while enabled.
    COURSE_ADAPTIVE_ALLOWLIST: str = ""
    # Computes and counts selection without state writes or delivery.
    COURSE_ADAPTIVE_SHADOW_ENABLED: bool = False
    # UIUX-008 lesson plan: onboarding-length budget + picture pronunciation
    # deck. Off = no `lesson_plan` in lesson payloads, original lessons.
    COURSE_LESSON_PLAN_ENABLED: bool = False
    # Stable user-id bucket (0-100) that receives plans while enabled.
    COURSE_LESSON_PLAN_ROLLOUT_PERCENT: int = 100
    # Comma-separated canonical user IDs that always receive plans while enabled.
    COURSE_LESSON_PLAN_ALLOWLIST: str = ""
    # One shared look for every lesson, practice and test card (web + Android).
    # Off = no `card_shell` in the course map, clients keep the previous look.
    COURSE_CARD_SHELL_ENABLED: bool = False
    # Stable user-id bucket (0-100) that sees the new look while enabled.
    COURSE_CARD_SHELL_ROLLOUT_PERCENT: int = 100
    # Comma-separated canonical user IDs that always see it while enabled.
    COURSE_CARD_SHELL_ALLOWLIST: str = ""
    # Cards to draw, type or assemble (openspec/changes/course-lesson-formats). They
    # come with the lesson plan and are drawn only in the shared card look.
    COURSE_WRITING_CARDS_ENABLED: bool = False
    # Stable user-id bucket (0-100) that gets them while enabled.
    COURSE_WRITING_CARDS_ROLLOUT_PERCENT: int = 0
    # Comma-separated canonical user IDs that always get them while enabled.
    COURSE_WRITING_CARDS_ALLOWLIST: str = ""
    # Which kinds of them: one can be taken out without the others.
    COURSE_WRITING_CARDS_KINDS: str = "trace,recall,type,blocks"
    # The streak after a break, after 50 days and after a long pause, and its
    # window (openspec/changes/course-streak-journey). On = open to every learner.
    # While off, only the listed comma-separated user IDs have it.
    COURSE_STREAK_JOURNEY_ENABLED: bool = False
    COURSE_STREAK_JOURNEY_ALLOWLIST: str = ""
    # Winning a broken streak back: the shortest streak that can be won back, the
    # lessons it takes and the local days there are for them.
    COURSE_STREAK_EARNBACK_MIN_STREAK: int = 3
    COURSE_STREAK_EARNBACK_LESSONS: int = 3
    COURSE_STREAK_EARNBACK_DAYS: int = 3
    # Quests (openspec/changes/course-quests-hub). On = open to every learner.
    # While off, only the listed comma-separated user IDs have it.
    COURSE_QUESTS_ENABLED: bool = False
    COURSE_QUESTS_ALLOWLIST: str = ""
    # Course friends (openspec/changes/course-friends). On = open to every
    # learner. While off, only the listed comma-separated user IDs have it,
    # and they can only find each other.
    COURSE_FRIENDS_ENABLED: bool = False
    COURSE_FRIENDS_ALLOWLIST: str = ""
    # Lenta and Trenirovka in place of Practice and AI Voice
    # (openspec/changes/story-series-training-hub). On = open to every learner.
    # While off, only the listed comma-separated user IDs have them.
    COURSE_STORIES_ENABLED: bool = False
    COURSE_STORIES_ALLOWLIST: str = ""
    # Where the videos of Lenta are, without the last slash. Empty = there is no series yet.
    COURSE_STORIES_MEDIA_URL: str = ""
    # Pro offer doors (app/services/pro_offer.py), comma-separated names. Empty =
    # every client keeps its previous Pro windows. Listed comma-separated user
    # IDs have every door while it is still closed for the others. `play_button` is
    # Google Play's own: its limit button then opens the subscription window in the browser.
    # `play_telegram` sends its learners a Telegram message after the day's last free lesson.
    PRO_OFFER_DOORS: str = ""
    PRO_OFFER_ALLOWLIST: str = ""
    # Reminder asks and widget offers (openspec/changes/course-reminder-optin).
    # On = open to every learner. While off, only the listed user IDs have it.
    COURSE_REMINDER_OPTIN_ENABLED: bool = False
    COURSE_REMINDER_OPTIN_ALLOWLIST: str = ""
    # SHA-256 fingerprints (AA:BB:…, comma-separated) of the certificates that
    # sign the published Android app. They let the app open /i/<code> itself.
    # Public, not a secret: the release workflow's RELEASE_CERT_SHA256. If Play
    # signs with another key, set both here, comma-separated.
    ANDROID_APP_LINK_SHA256: str = (
        "BC:E6:8C:94:59:D5:A9:5C:76:07:85:C7:D4:A5:2A:AD:"
        "E5:D9:57:EE:26:F8:28:08:4E:06:E7:BA:44:1D:85:02"
    )
    # Observes existing Smart shadow reservations only; grants no delivery.
    SMART_REMINDER_SHADOW_ENABLED: bool = False
    # D25 ordinary runtime with the automatic four-stage rollout and admission.
    SMART_REMINDER_ENABLED: bool = False
    # Separate Telegram send boundary; shared runtime/review still required.
    SMART_REMINDER_TELEGRAM_ENABLED: bool = False
    # ALR-14 (b) kill switch: a data-only FCM hint wakes the selected phone when
    # its Android Smart job is due. The hint grants nothing; the claim decides.
    SMART_REMINDER_ANDROID_WAKE_ENABLED: bool = True
    # Post-response/commit analysis and independent analysis-only retention.
    SMART_REMINDER_ANALYSIS_ENABLED: bool = False
    # D39 shadow (ALR-12 phase 2): record when the approved second same-day
    # contact for slipping learners would be due. Sends nothing.
    SMART_REMINDER_FOLLOWUP_SHADOW_ENABLED: bool = True
    # NXT-017 kill switch: log event-loop stalls (code locations only).
    EVENT_LOOP_WATCHDOG_ENABLED: bool = True
    # NXT-017 kill switch: load the Gemini SDK in a worker thread at startup so
    # the first voice request does not import it on the event loop.
    PROVIDER_SDK_PRELOAD_ENABLED: bool = True
    # Owner test accounts (comma-separated canonical user IDs) that join the
    # first rollout stage early; every consent/fence/drain guard still applies.
    SMART_REMINDER_EARLY_USER_IDS: str = ""
    # D43 platform choice (Android in use first, Telegram as the reserve).
    # Closed: no account and 0 percent. The owner opens every stage: his own
    # account IDs, then 10, then 100. A larger percent keeps the earlier accounts.
    SMART_REMINDER_PLATFORM_CHOICE_USER_IDS: str = ""
    SMART_REMINDER_PLATFORM_CHOICE_PERCENT: int = 0
    # First Android build that judges a grant without the phone's clock (X8).
    # Older builds stay on Telegram. Check it against the real X8 release
    # before opening; an empty or wrong value keeps every phone on Telegram.
    SMART_REMINDER_PLATFORM_MIN_ANDROID: str = "1.7.38"
    # X9, second step: a phone whose zone is set wrong (Moscow chosen, the screen
    # shows Tashkent) gets the day of the time on its screen, on every client.
    # Closed. Open it once the Android build with it is in use: an older build
    # keeps sending the wrong zone and would move the day back at each visit.
    LEARNER_ZONE_FIX_ENABLED: bool = False
    # Optional private Cloudflare R2 mirror for 24-hour aggregate snapshots;
    # no browser/client credentials, public URLs or raw feedback are stored.
    ADMIN_PWA_R2_AGGREGATE_ENABLED: bool = False
    ADMIN_PWA_R2_ACCOUNT_ID: str = ""
    ADMIN_PWA_R2_BUCKET: str = ""
    ADMIN_PWA_R2_ACCESS_KEY_ID: str = ""
    ADMIN_PWA_R2_SECRET_ACCESS_KEY: str = ""
    # Optional machine-to-machine, owner-triggered refresh of only approved
    # overview aggregates. Store a distinct random >=48-character secret in
    # Railway and the analytics GitHub Actions secrets; disabled when blank.
    ADMIN_PWA_MANUAL_AGGREGATE_REFRESH_TOKEN: str = ""
    # Kill switch for the additive full refresh (manifest + one section/platform
    # group per request) on the same owner endpoint. OFF keeps the legacy
    # `{}` and single-window contract exactly as before.
    ADMIN_PWA_FULL_REFRESH_ENABLED: bool = False
    # Independent kill switch; no public MCP resource/OAuth flow is mounted.
    ADMIN_PWA_MCP_ENABLED: bool = False
    # Never enable before complete OAuth consent UI, client registration and security review.
    ADMIN_PWA_MCP_TRANSPORT_ENABLED: bool = False
    # Owner-only Apple Web Push is active by default when Admin PWA and its
    # persistent VAPID/storage secrets are configured; platform consent remains mandatory.
    ADMIN_PWA_PUSH_ENABLED: bool = True
    ADMIN_PWA_PUSH_VAPID_PUBLIC_KEY: str = ""
    ADMIN_PWA_PUSH_STORAGE_KEY: str = ""
    # Sender starts automatically when the VAPID pair/subject and storage key validate.
    # ADMIN_PWA_PUSH_SEND_ENABLED=false remains an emergency kill switch.
    ADMIN_PWA_PUSH_SEND_ENABLED: bool = True
    # Unified error monitoring (openspec unified-error-monitoring D3/D7/D9).
    # off | owners | all; an unknown value means off. Each change redeploys.
    MONITORING_MODE: str = "off"
    MONITORING_PUSH_ENABLED: bool = False
    MONITORING_MINIAPP_ADAPTER_ENABLED: bool = False
    # The immutable commit this deployment was built from (40 hex). Railway
    # provides it for GitHub deployments; blank means no source links in the
    # Admin diagnostic detail. Never a `?v=` cache token.
    MONITORING_SOURCE_COMMIT: str = Field(
        default="", validation_alias=AliasChoices("MONITORING_SOURCE_COMMIT", "RAILWAY_GIT_COMMIT_SHA"))
    # URL-safe base64 raw 32-byte private EC scalar, matching the public VAPID key.
    ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY: str = ""
    ADMIN_PWA_PUSH_VAPID_SUBJECT: str = ""
    ADMIN_PWA_MCP_RESOURCE: str = ""
    # Trusted pre-registered public OAuth client; blank means fail closed.
    ADMIN_PWA_MCP_CLIENT_ID: str = ""
    ADMIN_PWA_MCP_REDIRECT_URI: str = ""
    ADMIN_PWA_PUBLIC_ORIGIN: str = ""
    # Optional parent-to-Shop owner bridge (EdDSA/Ed25519 JWS); fail-closed by default.
    ADMIN_PWA_SHOP_BRIDGE_ENABLED: bool = False
    ADMIN_PWA_SHOP_API_ORIGIN: str = ""
    ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY: str = ""
    # P7 learner business bridge (Shop S14), separate from the P3 customer
    # issuer and the owner bridge. Fail-closed: OFF until every value is valid.
    SHOP_P7_ENABLED: bool = False
    # Shop origin: issuer of Shop-signed tokens and audience of parent proofs.
    SHOP_P7_SHOP_ORIGIN: str = ""
    # This parent's audience/issuer string for P7 (its public HTTPS origin).
    SHOP_P7_PARENT_ORIGIN: str = ""
    # Shop Ed25519 public key (raw 32 bytes, base64url) for Premium QR tokens
    # and catalog snapshots; the parent never holds the Shop private key.
    SHOP_P7_SHOP_PUBLIC_KEY: str = ""
    # Parent Ed25519 private key (raw 32 bytes, base64url) for milestone proofs.
    SHOP_P7_SIGNING_KEY: str = ""
    # Trusted proxy header that carries the server-side IP country (e.g. a
    # CDN header). Blank means unknown country, so TJ-only features stay off.
    SHOP_P7_COUNTRY_HEADER: str = ""
    # Optional Android FCM delivery. With a blank project ID, Telegram and the
    # Android WorkManager status fallback continue without Firebase.
    ANDROID_FCM_PROJECT_ID: str = ""
    ANDROID_FCM_SERVICE_ACCOUNT_JSON: str = ""
    # Realtime Android push is introduced behind independent kill switches.
    # Payment decision push is unchanged and does not depend on these flags.
    ANDROID_PUSH_UPDATES_ENABLED: bool = False
    # Subscription/limit notices go to the Android app first and fall back to
    # Telegram when the phone does not confirm showing them.
    ANDROID_PUSH_NOTICES_ENABLED: bool = False

    # Google / Apple sign-in. Every provider fails closed: a blank client id
    # means the provider is omitted from the client's provider list, so the
    # button is hidden rather than shown and erroring.
    GOOGLE_OAUTH_ENABLED: bool = False
    # Credential Manager on Android returns a token minted for the WEB client
    # id. The desktop client id is separate and must never share an audience.
    GOOGLE_ANDROID_WEB_CLIENT_ID: str = ""
    GOOGLE_DESKTOP_CLIENT_ID: str = ""
    GOOGLE_DESKTOP_CLIENT_SECRET: str = ""
    APPLE_OAUTH_ENABLED: bool = False
    APPLE_SERVICE_ID: str = ""
    APPLE_TEAM_ID: str = ""
    APPLE_KEY_ID: str = ""
    # Apple signing key (.p8 contents). Never logged, never echoed.
    APPLE_PRIVATE_KEY: str = ""
    # https origin only, no path or query. Provider redirect URIs are built
    # from this, and both Google and Apple reject non-https redirects.
    OAUTH_REDIRECT_BASE_URL: str = ""
    # The isolated QA clients must not reopen an installed production client.
    # Unknown/empty values disable handoff without breaking authentication.
    OAUTH_NATIVE_RETURN_SCHEME: Literal["pomp-hsk-ai", "pomp-hsk-ai-qa"] | None = "pomp-hsk-ai"
    OAUTH_JWKS_CACHE_TTL_SECONDS: int = 3600
    OAUTH_HTTP_TIMEOUT_SECONDS: float = 8.0
    OAUTH_ID_TOKEN_MAX_AGE_SECONDS: int = 300

    @field_validator("OAUTH_NATIVE_RETURN_SCHEME", mode="before")
    @classmethod
    def native_return_scheme(cls, value):
        return value if isinstance(value, str) and value in {"pomp-hsk-ai", "pomp-hsk-ai-qa"} else None

    DEFAULT_LANGUAGE: str = "tj"
    LOG_LEVEL: str = "INFO"
    ENABLE_RICH_MESSAGES: bool = True

    AIRTABLE_API_KEY: str = ""
    AIRTABLE_BASE_ID: str = ""
    AIRTABLE_USERS_TABLE: str = "Users"
    AIRTABLE_PAYMENTS_TABLE: str = "Payments"
    AIRTABLE_REFERRALS_TABLE: str = "Referrals"
    AIRTABLE_CHAT_SUMMARY_TABLE: str = "ChatSummary"
    AIRTABLE_CHAT_ARCHIVE_TABLE: str = "ChatArchive"    

    @property
    def admin_id_list(self) -> List[int]:
        return [int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip()]

    @property
    def feedback_notify_chat_id_list(self) -> List[int]:
        return [int(x.strip()) for x in self.FEEDBACK_NOTIFY_CHAT_IDS.split(",") if x.strip()]

    @property
    def ai_enabled(self) -> bool:
        """Kamida bitta AI provayder (Gemini yoki OpenAI) sozlangan bo'lsa True."""
        return bool(self.GEMINI_API_KEY or self.OPENAI_API_KEY)


settings = Settings()
COURSE_MODE_ENABLED = True
# ENABLE_RICH_MESSAGES = True  # Moved to Settings class
