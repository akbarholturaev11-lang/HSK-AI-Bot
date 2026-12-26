package com.pomp.hskai

import com.pomp.hskai.core.design.components.HoldCardShell
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.PompSpacing
import androidx.compose.foundation.layout.Row
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.selected

import android.content.ActivityNotFoundException
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.graphics.Bitmap
import android.os.Bundle
import androidx.activity.compose.BackHandler
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.WarningAmber
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import com.pomp.hskai.core.design.components.FullScreenDialogInsets
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTertiaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.core.view.doOnPreDraw
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.viewmodel.compose.viewModel
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.auth.AuthState
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.auth.authActivity
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.drawEdgeToEdge
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.notify.NO_WINDOW_MILLIS
import com.pomp.hskai.core.notify.ReminderSwitchStep
import com.pomp.hskai.core.notify.StudyNotifications
import com.pomp.hskai.core.notify.StudyReminderScheduler
import com.pomp.hskai.core.notify.openSettings
import com.pomp.hskai.core.notify.permission
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRefreshGate
import com.pomp.hskai.core.navigation.DestinationRequest
import com.pomp.hskai.core.navigation.SessionViewModelStoreOwner
import com.pomp.hskai.core.navigation.toTab
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.feature.auth.LinkScreen
import com.pomp.hskai.feature.feedback.BugReportDialog
import com.pomp.hskai.feature.feedback.BugReportIntroSheet
import com.pomp.hskai.feature.feedback.ShakeToReport
import com.pomp.hskai.feature.feedback.captureReportScreen
import com.pomp.hskai.feature.auth.LinkViewModel
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet as ModalBottomSheet
import com.pomp.hskai.core.navigation.MainScaffold
import com.pomp.hskai.core.navigation.MainTab
import com.pomp.hskai.feature.course.CourseScreen
import com.pomp.hskai.feature.course.CourseViewModel
import com.pomp.hskai.feature.course.QuestOpeningDialog
import com.pomp.hskai.feature.course.QuestsScreen
import com.pomp.hskai.feature.course.SkipTestScreen
import com.pomp.hskai.feature.course.SkipTestViewModel
import com.pomp.hskai.feature.course.StudySetupSheet
import com.pomp.hskai.feature.course.StudySetupViewModel
import com.pomp.hskai.feature.moments.LocalStreakMoments
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.rememberHomeMomentHistory
import com.pomp.hskai.feature.moments.ProvideStreakMoments
import com.pomp.hskai.feature.moments.streakMoments
import com.pomp.hskai.feature.optin.CourseHomeAsks
import com.pomp.hskai.feature.optin.HeldLook
import com.pomp.hskai.feature.optin.HeldLooks
import com.pomp.hskai.feature.optin.LocalReminderOptin
import com.pomp.hskai.feature.optin.NewScene
import com.pomp.hskai.feature.optin.ProvideReminderOptin
import com.pomp.hskai.feature.optin.SettingsWidgetOffer
import com.pomp.hskai.feature.optin.band
import com.pomp.hskai.feature.optin.opensByItself
import com.pomp.hskai.feature.optin.refusedNotifications
import com.pomp.hskai.feature.moments.StreakMomentScreen
import com.pomp.hskai.feature.moments.StreakRepairDialog
import com.pomp.hskai.feature.moments.StreakMoments
import com.pomp.hskai.feature.moments.RecapPlan
import com.pomp.hskai.feature.moments.RecapScreen
import com.pomp.hskai.feature.moments.YearReviewPlan
import com.pomp.hskai.feature.moments.StreakReturnSheet
import com.pomp.hskai.feature.moments.StreakWindow
import com.pomp.hskai.feature.moments.YearReviewScreen
import com.pomp.hskai.feature.dictionary.DictionaryActions
import com.pomp.hskai.feature.dictionary.DictionaryScreen
import com.pomp.hskai.feature.dictionary.DictionaryViewModel
import com.pomp.hskai.feature.foundation.FoundationActivity
import com.pomp.hskai.data.api.YearReviewDto
import com.pomp.hskai.data.api.AndroidOnboardingStatusDto
import com.pomp.hskai.feature.onboarding.GuestLiDraft
import com.pomp.hskai.feature.onboarding.LiGuestEntry
import com.pomp.hskai.feature.onboarding.onboardingAsks
import com.pomp.hskai.feature.profile.awaitShortAccessEnd
import java.io.IOException
import com.pomp.hskai.feature.onboarding.OnboardingScreen
import com.pomp.hskai.feature.onboarding.OnboardingViewModel
import com.pomp.hskai.feature.profile.IdentitiesViewModel
import com.pomp.hskai.feature.profile.IdentitiesViewModelFactory
import com.pomp.hskai.feature.profile.LanguagePicker
import com.pomp.hskai.feature.profile.DailyGoalPicker
import androidx.compose.foundation.lazy.rememberLazyListState
import com.pomp.hskai.feature.profile.InboxScreen
import com.pomp.hskai.feature.profile.InboxViewModel
import com.pomp.hskai.feature.profile.ProfileScreen
import com.pomp.hskai.feature.profile.ProfileSettingsViewModel
import com.pomp.hskai.feature.profile.AccountDeletionViewModel
import com.pomp.hskai.feature.profile.ProfileViewModel
import com.pomp.hskai.feature.profile.labelRes
import com.pomp.hskai.feature.offline.OfflineBanner
import com.pomp.hskai.feature.offline.OfflineRequired
import com.pomp.hskai.feature.offline.rememberOfflineReconnect
import com.pomp.hskai.feature.practice.DrillMode
import com.pomp.hskai.feature.practice.PracticeEntry
import com.pomp.hskai.feature.practice.PracticeRequest
import com.pomp.hskai.feature.practice.PracticeSection
import com.pomp.hskai.feature.practice.practiceOpenEvent
import com.pomp.hskai.feature.practice.section
import com.pomp.hskai.feature.practice.ReadyPhrasesScreen
import com.pomp.hskai.feature.practice.toRequest
import com.pomp.hskai.feature.practice.PracticeScreen
import com.pomp.hskai.feature.practice.PracticeViewModel
import com.pomp.hskai.feature.practice.WordDrillScreen
import com.pomp.hskai.feature.practice.WordDrillViewModel
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.settings.DailyGoal
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.TodayTask
import com.pomp.hskai.feature.lesson.LessonOutcome
import com.pomp.hskai.feature.lesson.LessonEntryOverlay
import com.pomp.hskai.feature.lesson.LearningLoopLeaseGuard
import com.pomp.hskai.feature.lesson.LessonScreen
import com.pomp.hskai.feature.lesson.LessonViewModel
import com.pomp.hskai.feature.lesson.LessonWay
import com.pomp.hskai.feature.lesson.RhythmHalfSwitch
import com.pomp.hskai.feature.lesson.RhythmStart
import com.pomp.hskai.feature.ad.AdScreen
import com.pomp.hskai.feature.ad.AdViewModel
import com.pomp.hskai.feature.hint.HintsViewModel
import com.pomp.hskai.feature.limit.rememberLimitGate
import com.pomp.hskai.feature.subscription.SubscriptionCheckoutHost
import com.pomp.hskai.feature.update.MandatoryUpdateGate
import com.pomp.hskai.feature.update.UpdateInstallMonitor
import com.pomp.hskai.feature.update.UpdateNoticeScreen
import com.pomp.hskai.feature.limit.LimitGate
import com.pomp.hskai.feature.limit.SectionLimitOverlay
import com.pomp.hskai.data.api.ChallengeDto
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.feature.rating.ChallengeRunScreen
import com.pomp.hskai.feature.rating.ChallengeRunViewModel
import com.pomp.hskai.feature.rating.FriendsScreen
import com.pomp.hskai.feature.rating.FriendsSheets
import com.pomp.hskai.feature.rating.FriendsViewModel
import com.pomp.hskai.feature.rating.RatingChallengesScreen
import com.pomp.hskai.feature.rating.RatingScreen
import com.pomp.hskai.feature.rating.RatingTab
import com.pomp.hskai.feature.rating.RatingUserScreen
import com.pomp.hskai.feature.rating.RatingViewModel
import com.pomp.hskai.feature.rating.placedIn
import com.pomp.hskai.feature.voice.VoiceScreen
import com.pomp.hskai.feature.voice.VoiceV8Actions
import com.pomp.hskai.feature.voice.VoiceV8Prefs
import com.pomp.hskai.feature.voice.VoiceV8Topic
import com.pomp.hskai.feature.voice.VoiceV8Screen
import com.pomp.hskai.feature.voice.VoiceViewModel
import java.util.UUID
import java.time.LocalDate
import androidx.lifecycle.lifecycleScope
import com.pomp.hskai.core.design.components.LocalNewLabels
import com.pomp.hskai.core.design.components.NewLabels
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.feature.course.QuestBeganDialog
import com.pomp.hskai.feature.course.studySetupMayShow
import kotlinx.coroutines.flow.first
import com.pomp.hskai.widget.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collect

/**
 * The app's one screen host. The system starts it as [AppActivity]; the
 * component name `.MainActivity` is the launcher entry (see [AppActivity]).
 */
open class MainActivity : ComponentActivity() {

    private val requestedDestination = MutableStateFlow<DestinationRequest?>(null)

    // Resources are resolved when the activity is built, so the account's
    // language has to be in place before anything is inflated.
    override fun attachBaseContext(newBase: Context) {
        super.attachBaseContext(AppLocale.wrap(newBase))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        drawEdgeToEdge()

        val app = application as HskAiApplication
        deliverEntry(intent?.data?.toString(), callsBack = callsBack(intent))
        if (savedInstanceState == null) recordNativeEntry(intent)

        val streakMoments = app.streakMoments()
        val newLabels = NewLabels.of(app.appSettings)

        setContent {
            PompHskAiTheme {
                UpdateInstallMonitor()
                MandatoryUpdateGate {
                    val destination by requestedDestination.collectAsStateWithLifecycle()
                    com.pomp.hskai.feature.assistant.AssistantHost(app, ::deliverDestination) {
                        ProvideStreakMoments(streakMoments) { CompositionLocalProvider(LocalNewLabels provides newLabels) {
                            ProvideReminderOptin(app) {
                                AppRoot(
                                    app = app,
                                    requestedDestination = destination,
                                    onDestinationConsumed = { requestedDestination.value = null },
                                )
                            }
                        } }
                    }
                }
            }
        }
        // After the first frame: the last crash record, exit reasons and a flush.
        window.decorView.doOnPreDraw { view ->
            view.post { runCatching { app.diagnostics.afterFirstFrame() } }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        deliverEntry(intent.data?.toString(), callsBack = callsBack(intent))
        recordNativeEntry(intent)
    }

    private fun recordNativeEntry(intent: Intent?) {
        val source = intent?.getStringExtra(WidgetIntents.SOURCE)
        val name = when (source) {
            "widget" -> "android_widget_opened"
            "notification" -> "android_notification_opened"
            else -> return
        }
        val app = application as HskAiApplication
        val id = if (source == "notification") intent.getStringExtra(WidgetIntents.EVENT_ID) ?: UUID.randomUUID().toString()
            else UUID.randomUUID().toString()
        lifecycleScope.launch { app.widgetCoordinator.event(name, id) }
        if (source == "notification") {
            // The countdown card is measured apart from the ordinary reminder.
            if (StudyNotifications.wasCard(app, id)) lifecycleScope.launch {
                app.widgetCoordinator.event(COUNTDOWN_OPENED, countdownEventId(COUNTDOWN_OPENED, id))
            }
            com.pomp.hskai.core.notify.SmartStudyOpenHint.parse(
                intent?.getStringExtra(WidgetIntents.SMART_JOB),
                intent?.getStringExtra(WidgetIntents.SMART_PROOF),
                intent?.getStringExtra(WidgetIntents.SMART_EPOCH),
            )?.let { hint -> lifecycleScope.launch { app.studyReminderCoordinator.recordOpen(hint) } }
        }
    }

    private fun callsBack(intent: Intent?): Boolean =
        intent?.getStringExtra(WidgetIntents.SOURCE) in setOf("widget", "notification")

    private fun deliverDestination(raw: String?) = deliverEntry(raw, callsBack = false)

    private fun deliverEntry(raw: String?, callsBack: Boolean) {
        // Returning from the browser must preserve the current auth proof and
        // any course destination queued before sign-in. URI data proves nothing.
        if (DeepLinkRouter.isAuthReturn(raw) || DeepLinkRouter.isShopReturn(raw)) return
        com.pomp.hskai.core.auth.SignupReferral.fromUri(raw)?.let { code ->
            (application as HskAiApplication).authRepository.updateSignupReferralCode(code)
            return
        }
        requestedDestination.value = DeepLinkRouter.resolve(raw)?.let { destination ->
            // Someone without an account came by an invitation: the code fills the
            // sign-up field, as with today's referral link. Ignored when signed in.
            if (destination is AppDestination.Friend) {
                (application as HskAiApplication).authRepository.updateSignupReferralCode(destination.code)
            }
            DestinationRequest(
                id = UUID.randomUUID().toString(),
                destination = destination,
                callsBack = callsBack,
            )
        }
    }
}

@Composable
private fun AppRoot(
    app: HskAiApplication,
    requestedDestination: DestinationRequest?,
    onDestinationConsumed: () -> Unit,
) {
    val authRepository = app.authRepository
    val authState by authRepository.state.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    var offlineCourseEntry by rememberSaveable { mutableStateOf(false) }
    var launchSplashAnimationFinished by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        authRepository.bootstrap()
    }
    val onLaunchSplashAnimationFinished = { launchSplashAnimationFinished = true }

    if (authState == AuthState.Unknown || !launchSplashAnimationFinished) {
        SplashScreen(onLaunchSplashAnimationFinished)
    } else when (val state = authState) {
        AuthState.Unknown -> SplashScreen(onLaunchSplashAnimationFinished)

        is AuthState.BootstrapFailed -> {
            val courseEntry = offlineCourseEntry || requestedDestination?.destination?.toTab() == MainTab.COURSE
            LaunchedEffect(courseEntry) {
                if (courseEntry) {
                    offlineCourseEntry = true
                    onDestinationConsumed() // Retry must not unexpectedly auto-launch a lesson later.
                }
            }
            if (courseEntry) {
                OfflineCourseEntry(
                    app = app,
                    onRetry = { scope.launch { authRepository.bootstrap() } },
                )
            } else {
                BootstrapErrorScreen(
                    errorRes = state.error.messageRes,
                    onRetry = { scope.launch { authRepository.bootstrap() } },
                )
            }
        }

        AuthState.Unauthenticated -> {
            val sessionOwner = rememberSessionViewModelStoreOwner()
            val viewModel: LinkViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = LinkViewModelFactory(authRepository),
            )
            val linkState by viewModel.state.collectAsStateWithLifecycle()
            val localeHost = LocalContext.current
            var loginLanguage by remember { mutableStateOf(AppLocale.current(localeHost)) }
            LaunchedEffect(Unit) {
                app.clearLocalData()
                if (AppLocale.clear(localeHost)) {
                    localeHost.authActivity()?.recreate()
                } else {
                    // The link itself is reserved only when a provider is
                    // tapped, so switching language here costs no link row.
                    viewModel.loadProviders()
                }
            }
            var previewLoaded by remember { mutableStateOf(false) }
            var preview by remember { mutableStateOf<AndroidOnboardingStatusDto?>(null) }
            var initialDraft by remember { mutableStateOf<GuestLiDraft?>(null) }
            LaunchedEffect(Unit) {
                preview = app.onboardingRepository.guestPreview()
                if (preview != null) initialDraft = app.guestLiDraftStore.read()
                previewLoaded = true
            }
            val chooseLanguage: (AppLanguage) -> Unit = { language ->
                loginLanguage = language
                if (AppLocale.choose(localeHost, language)) localeHost.authActivity()?.recreate()
            }
            val provider: @Composable (Boolean, (() -> Unit)?) -> Unit = { signup, onBack ->
                val providerScope = rememberCoroutineScope()
                var draftError by remember { mutableStateOf(false) }
                fun startProvider(action: () -> Unit) {
                    providerScope.launch {
                        draftError = false
                        try {
                            if (signup) {
                                if (!app.guestLiDraftStore.arm()) {
                                    draftError = true
                                    return@launch
                                }
                            } else app.guestLiDraftStore.clear()
                            action()
                        } catch (_: IOException) {
                            draftError = true
                        }
                    }
                }
                LinkScreen(
                    state = if (draftError) linkState.copy(error = ApiError.Unknown) else linkState,
                    language = loginLanguage,
                    onLanguageSelected = chooseLanguage,
                    onContinueWithTelegram = {
                        startProvider { viewModel.continueWithTelegram(AppLocale.current(localeHost)) }
                    },
                    onSignInWithGoogle = {
                        startProvider { viewModel.signInWithGoogle(localeHost.authActivity(), AppLocale.current(localeHost)) }
                    },
                    onSignInWithApple = {
                        startProvider { viewModel.signInWithApple(AppLocale.current(localeHost)) }
                    },
                    onBrowserUrlOpened = viewModel::browserUrlOpened,
                    onTelegramUrlOpened = viewModel::telegramUrlOpened,
                    onExternalLaunchFailed = viewModel::externalLaunchFailed,
                    onDismissWaiting = viewModel::dismissWaiting,
                    signup = signup,
                    onBack = onBack,
                )
            }
            val availablePreview = preview
            when {
                !previewLoaded -> LaunchWaitScreen()
                availablePreview == null -> provider(false, null)
                else -> LiGuestEntry(
                    repository = app.onboardingRepository, preview = availablePreview, initialDraft = initialDraft,
                    owner = sessionOwner, language = loginLanguage, onLanguageSelected = chooseLanguage,
                    saveDraft = app.guestLiDraftStore::save, provider = provider,
                )
            }
        }

        is AuthState.SignedIn -> {
            // Offline the app opens on the account the server last confirmed:
            // the dictionary and the course map work, every other section says
            // it needs the internet, and the app lets itself back in. One
            // branch for both states, so coming back online keeps the screen.
            val offline = state is AuthState.Offline
            val reconnect = if (offline) rememberOfflineReconnect { authRepository.bootstrap() } else null
            LaunchedEffect(Unit) { offlineCourseEntry = false }
            val localeHost = LocalContext.current
            var localeReady by rememberSaveable(state.account.language.backendCode) {
                mutableStateOf(false)
            }
            LaunchedEffect(state.account.language) {
                if (AppLocale.sync(localeHost, state.account.language)) {
                    val activity = localeHost as? Activity
                    if (activity != null) {
                        activity.recreate()
                    } else {
                        localeReady = true
                    }
                } else {
                    localeReady = true
                }
            }
            if (!localeReady) {
                LaunchWaitScreen()
                return
            }
            val sessionOwner = rememberSessionViewModelStoreOwner()
            var websiteOpening by remember(sessionOwner) { mutableStateOf(false) }
            val openWithAccount: (String) -> Unit = { url ->
                if (!websiteOpening) {
                    websiteOpening = true
                    scope.launch {
                        try {
                            when (val result = authRepository.openWebsite(url) { openExternal(localeHost, it) }) {
                                is ApiResult.Success -> Unit
                                is ApiResult.Failure -> android.widget.Toast.makeText(
                                    localeHost, result.error.messageRes, android.widget.Toast.LENGTH_LONG,
                                ).show()
                            }
                        } finally { websiteOpening = false }
                    }
                }
            }
            val openSignedInExternal: (String) -> Unit = { url ->
                if (com.pomp.hskai.core.auth.websiteDestination(url) == null) openExternal(localeHost, url)
                else openWithAccount(url)
            }
            val onboardingViewModel: OnboardingViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = OnboardingViewModel.Factory(
                    repository = app.onboardingRepository,
                    language = state.account.language.backendCode,
                    claimGuestDraft = {
                        try { app.guestLiDraftStore.takeArmed() } catch (_: IOException) { null }
                    },
                ),
            )
            val onboardingState by onboardingViewModel.state.collectAsStateWithLifecycle()
            val activityFeedback: com.pomp.hskai.feature.feedback.ActivityFeedbackViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = object : androidx.lifecycle.ViewModelProvider.Factory {
                    @Suppress("UNCHECKED_CAST")
                    override fun <T : androidx.lifecycle.ViewModel> create(modelClass: Class<T>): T =
                        com.pomp.hskai.feature.feedback.ActivityFeedbackViewModel(app.activityFeedbackRepository) as T
                })
            val feedbackState by activityFeedback.state.collectAsStateWithLifecycle()
            val courseViewModel: CourseViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = CourseViewModel.Factory(app.courseRepository),
            )
            val courseState by courseViewModel.state.collectAsStateWithLifecycle()
            val streakMomentEnvironment = LocalStreakMoments.current
            // One look for lesson, practice and test cards (server `card_shell`).
            val cardShell = courseState.map?.cardShell == true
            LaunchedEffect(courseState.map?.botUsername) {
                streakMomentEnvironment?.botUsername = courseState.map?.botUsername
            }
            // The first automatic widget prompt must wait until the HSK 3.0
            // announcement has either been ruled out or acknowledged by server.
            // Stale cached eligibility is ignored; a failed refresh must not
            // leave the widget prompt blocked indefinitely.
            val hsk30PromoMustPrecedeWidget = courseState.isLoading ||
                courseState.isRefreshing || courseState.isClaimingHsk30Promo ||
                courseState.hsk30PromoVisible ||
                (!courseState.isStale && !courseState.hasAttemptedHsk30Promo &&
                    courseState.map?.hsk30?.promo?.eligible == true)
            val studySetupViewModel: StudySetupViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = StudySetupViewModel.Factory(app.studyPreferencesRepository),
            )
            val studySetupState by studySetupViewModel.state.collectAsStateWithLifecycle()
            val pinyin by app.appSettings.pinyinVisibility
                .collectAsStateWithLifecycle(initialValue = PinyinVisibility.DEFAULT)
            val practiceViewModel: PracticeViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = PracticeViewModel.Factory(
                    repository = app.featureRepository,
                    courseRepository = app.courseRepository,
                    audioPlayer = app.lessonAudioPlayer,
                ),
            )
            val practiceState by practiceViewModel.state.collectAsStateWithLifecycle()
            val voiceViewModel: VoiceViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = VoiceViewModel.Factory(
                    repository = app.featureRepository,
                    recorder = app.voiceRecorder,
                    courseRepository = app.courseRepository,
                    audioPlayer = app.lessonAudioPlayer,
                    liveVoiceGateway = app.liveVoiceGateway,
                    liveVoiceAudioEngine = app.liveVoiceAudioEngine,
                ),
            )
            val voiceState by voiceViewModel.state.collectAsStateWithLifecycle()
            val profileViewModel: ProfileViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = ProfileViewModel.Factory(app.featureRepository, app.learningLoopRepository),
            )
            val profileState by profileViewModel.state.collectAsStateWithLifecycle()
            val identitiesViewModel: IdentitiesViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = IdentitiesViewModelFactory(app.authRepository, onLinked = profileViewModel::load),
            )
            val identitiesState by identitiesViewModel.state.collectAsStateWithLifecycle()
            val hintsViewModel: HintsViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = HintsViewModel.Factory(app.featureRepository),
            )
            val hints by hintsViewModel.hints.collectAsStateWithLifecycle()
            val ratingViewModel: RatingViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = RatingViewModel.Factory(app.featureRepository),
            )
            val ratingState by ratingViewModel.state.collectAsStateWithLifecycle()
            val friendsViewModel: FriendsViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = FriendsViewModel.Factory(app.featureRepository),
            )
            val friendsState by friendsViewModel.state.collectAsStateWithLifecycle()
            // Off for this learner: every screen stays as it was and nothing is asked.
            val hasFriends = courseState.map?.friends == true && !friendsState.closed
            val inboxViewModel: InboxViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = InboxViewModel.Factory(app.featureRepository),
            )
            val inboxState by inboxViewModel.state.collectAsStateWithLifecycle()
            val inboxListState = rememberLazyListState()
            var inboxOpen by remember { mutableStateOf(false) }
            var questsOpen by remember { mutableStateOf(false) }
            var streakOpen by remember { mutableStateOf(false) }

            val settingsViewModel: ProfileSettingsViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = ProfileSettingsViewModel.Factory(
                    courseRepository = app.courseRepository,
                    authRepository = authRepository,
                    writeStudyReminder = app::setStudyReminder,
                ),
            )
            val settingsState by settingsViewModel.state.collectAsStateWithLifecycle()
            val accountDeletionViewModel: AccountDeletionViewModel = viewModel(
                viewModelStoreOwner = sessionOwner,
                factory = AccountDeletionViewModel.Factory(app.accountDeletionRepository),
            )
            val accountDeletionState by accountDeletionViewModel.state.collectAsStateWithLifecycle()
            val settingsReload by settingsViewModel.reload.collectAsStateWithLifecycle()
            var languagePickerOpen by remember { mutableStateOf(false) }
            var dictionaryOpen by remember { mutableStateOf(false) }
            var phrasebookOpen by remember { mutableStateOf(false) }
            var adRequest by remember { mutableStateOf<AdRequest?>(null) }
            var screenCenterAdAsked by rememberSaveable { mutableStateOf(false) }
            val optin = LocalReminderOptin.current
            val adsUnlockedAfterLimit by app.appSettings.adsUnlockedAfterLimit
                .collectAsStateWithLifecycle(initialValue = false)
            var limitOverlayVisible by remember { mutableStateOf(false) }
            var widgetSetupOpen by remember { mutableStateOf(false) }
            var updateNoticeOpen by rememberSaveable { mutableStateOf(false) }
            var widgetPlacedNotice by remember { mutableStateOf(false) }
            var widgetPromptFromOnboarding by rememberSaveable { mutableStateOf(false) }
            var widgetOfferHandled by rememberSaveable { mutableStateOf(false) }
            // The post-onboarding notification/widget offer waits until the
            // learner leaves the first automatically opened lesson.
            var onboardingFirstLessonFinished by rememberSaveable { mutableStateOf(false) }
            var widgetForegroundTick by remember { mutableStateOf(0) }
            val widgetLifecycle = LocalLifecycleOwner.current.lifecycle
            val widgetSession by app.widgetStore.state.collectAsStateWithLifecycle(initialValue = WidgetSession())
            val widgetTheme by app.appSettings.themeMode.collectAsStateWithLifecycle(initialValue = com.pomp.hskai.core.settings.AppThemeMode.DEFAULT)
            LaunchedEffect(widgetSession.epoch, widgetSession.linked, widgetForegroundTick, offline) {
                if (widgetSession.linked) {
                    app.smartPreferenceBridge.enableDefault(widgetSession.epoch, StudyNotifications.canPost(localeHost))
                    if (!offline) app.smartPreferenceBridge.sync(widgetSession.epoch)
                }
            }
            val sessionEpoch = remember { app.widgetStore.state }
            // Capture the account generation before the foreground request can publish anything.
            var widgetEpoch by remember { mutableStateOf<String?>(null) }
            LaunchedEffect(Unit) {
                widgetEpoch = sessionEpoch.first().epoch
                app.widgetCoordinator.flushEvents()
            }
            LaunchedEffect(courseState.snapshot, widgetEpoch, widgetTheme) {
                val epoch = widgetEpoch ?: return@LaunchedEffect
                courseState.snapshot?.let { app.widgetCoordinator.publishForeground(it, epoch) }
            }
            DisposableEffect(widgetLifecycle) {
                val observer = com.pomp.hskai.core.navigation.foregroundReturnObserver {
                    widgetForegroundTick += 1
                }
                widgetLifecycle.addObserver(observer)
                onDispose { widgetLifecycle.removeObserver(observer) }
            }
            LaunchedEffect(widgetForegroundTick, offline) {
                if (widgetForegroundTick > 0 && !offline) {
                    courseViewModel.load()
                    // External Pro grants/expiry must reach the shared access refresh effect.
                    profileViewModel.load()
                    if (inboxOpen) inboxViewModel.load()
                }
            }

            // The map says whether the reminder asks are open. They replace every
            // window that opened by itself: the system's one after sign-in and the
            // widget offer of each day (E3-E6 come at a lesson's end instead). So
            // those wait for that word.
            val freshMap = courseState.map?.takeIf { !courseState.isStale }
            val ownWindows = opensByItself(courseState.map, courseState.isStale, offline)

            // Onboarding uses the same full-screen widget prompt as the daily reminder.
            // The widget offer stays in this position; only the old Pro/trial
            // interruption after onboarding was removed.
            LaunchedEffect(onboardingState.launch, hsk30PromoMustPrecedeWidget, onboardingFirstLessonFinished, ownWindows) {
                if (hsk30PromoMustPrecedeWidget ||
                    (onboardingState.launch != null && !onboardingFirstLessonFinished)
                ) return@LaunchedEffect
                if (onboardingState.launch != null && !widgetOfferHandled && !widgetSetupOpen) {
                    val today = LocalDate.now().toString()
                    if (onboardingState.ui.optin) {
                        // E2 offered it among the questions: nothing asks again today.
                        app.widgetStore.markInstallPromptShown(today)
                        widgetOfferHandled = true
                        return@LaunchedEffect
                    }
                    if (!ownWindows) return@LaunchedEffect
                    val session = app.widgetStore.read()
                    val installed = WidgetScheduler.hasWidgets(localeHost)
                    if (
                        WidgetInstallPromptPolicy.shouldAutoShow(
                            installed = installed,
                            lastShownDay = session.lastInstallPromptDay,
                            today = today,
                        )
                    ) {
                        app.widgetStore.markOffered()
                        app.widgetStore.markInstallPromptShown(today)
                        widgetPromptFromOnboarding = true
                        widgetSetupOpen = true
                        app.widgetStore.enqueue(AndroidWidgetEvent("android_widget_onboarding_viewed"))
                        app.applicationScope.launch { app.widgetCoordinator.flushEvents() }
                    } else {
                        widgetOfferHandled = true
                    }
                }
            }

            // Existing accounts already loaded course/profile in their ViewModel init.
            // Refresh only when this process has just completed onboarding; launch
            // stays null for an account that arrived already onboarded.
            LaunchedEffect(onboardingState.launch) {
                if (onboardingState.launch != null) {
                    courseViewModel.load()
                    profileViewModel.load()
                }
            }

            // Back online: re-read what could not load while offline. Tabs that
            // load on first open do it from the effect on the selected tab.
            var wasOffline by remember { mutableStateOf(offline) }
            LaunchedEffect(offline) {
                if (offline) {
                    wasOffline = true
                } else if (wasOffline) {
                    if (!onboardingViewModel.state.value.completed) {
                        onboardingViewModel.loadStatus(showSplash = false)
                    }
                    courseViewModel.load()
                    profileViewModel.load()
                }
            }
            // Offline — or back online before the answer arrives — the server
            // has not said whether onboarding is done. The app opens on what it
            // has rather than starting onboarding over.
            val onboardingUnknown = offline ||
                (wasOffline && !onboardingState.completed && onboardingState.error != null)

            // Existing learners who still have no widget see the same prompt once per
            // local day when the app returns to the foreground, until the asks are open.
            LaunchedEffect(
                widgetForegroundTick,
                onboardingState.completed,
                onboardingState.launch,
                widgetOfferHandled,
                widgetSetupOpen,
                studySetupState.visible,
                widgetSession.lastInstallPromptDay,
                hsk30PromoMustPrecedeWidget,
                onboardingFirstLessonFinished,
                ownWindows,
            ) {
                if (!ownWindows || !onboardingState.completed || widgetSetupOpen || studySetupState.visible ||
                    hsk30PromoMustPrecedeWidget ||
                    (onboardingState.launch != null && !onboardingFirstLessonFinished)
                ) {
                    return@LaunchedEffect
                }
                if (onboardingState.launch != null && !widgetOfferHandled) {
                    return@LaunchedEffect
                }

                val today = LocalDate.now().toString()
                val installed = WidgetScheduler.hasWidgets(localeHost)
                if (
                    WidgetInstallPromptPolicy.shouldAutoShow(
                        installed = installed,
                        lastShownDay = widgetSession.lastInstallPromptDay,
                        today = today,
                    )
                ) {
                    app.widgetStore.markInstallPromptShown(today)
                    widgetPromptFromOnboarding = false
                    widgetSetupOpen = true
                    app.widgetStore.enqueue(AndroidWidgetEvent("android_widget_daily_prompt_viewed"))
                    app.applicationScope.launch { app.widgetCoordinator.flushEvents() }
                }
            }

            LaunchedEffect(courseState.map?.studySetup) {
                studySetupViewModel.sync(courseState.map?.studySetup)
                // The daily goal belongs to the account, not to the phone. The
                // local copy is only a mirror so the profile can draw before
                // the map arrives; the server's answer always wins.
                courseState.map?.studySetup?.dailyGoalXp
                    ?.takeIf { it > 0 }
                    ?.let { app.appSettings.setDailyGoal(it) }
            }

            // The blocks arrive with the map, but they belong to every
            // section, so they are handed to their own holder rather than
            // read off the course screen's state.
            LaunchedEffect(courseState.map?.hints) {
                hintsViewModel.onMapLoaded(courseState.map?.hints.orEmpty())
            }

            LaunchedEffect(studySetupState.refreshVersion) {
                if (studySetupState.refreshVersion > 0) {
                    courseViewModel.load()
                    profileViewModel.load()
                }
            }

            LaunchedEffect(settingsReload) {
                if (settingsReload > 0) {
                    courseViewModel.load()
                    profileViewModel.load()
                }
            }

            LaunchedEffect(profileState.profileRevision) {
                if (profileState.profileRevision > 0) ratingViewModel.refreshIfLoaded()
            }

            val context = LocalContext.current
            val notificationPrimerSeen by app.appSettings.notificationPrimerSeen
                .collectAsStateWithLifecycle(initialValue = true)
            var studyPermissionEpoch by rememberSaveable { mutableStateOf<String?>(null) }
            // When the switch of Settings opened the system window; 0 while nothing of the learner's own waits.
            var switchAskedAt by remember { mutableLongStateOf(0L) }
            val notificationWindowSeen by app.appSettings.notificationWindowSeen
                .collectAsStateWithLifecycle(initialValue = null)
            val notificationPermission = rememberLauncherForActivityResult(
                ActivityResultContracts.RequestPermission()
            ) { granted ->
                app.applicationScope.launch { app.appSettings.setNotificationWindowSeen() }
                val requestedEpoch = studyPermissionEpoch
                val unseen = !granted && android.os.SystemClock.elapsedRealtime() - switchAskedAt < NO_WINDOW_MILLIS
                // The switch goes on when the learner comes back with notifications allowed.
                if (unseen && StudyNotifications.openSettings(context)) return@rememberLauncherForActivityResult
                studyPermissionEpoch = null
                if (granted && requestedEpoch != null)
                    settingsViewModel.setStudyNotifications(true, requestedEpoch)
            }

            val asksKnown = freshMap != null
            LaunchedEffect(freshMap?.optin, asksKnown) { optin?.due(freshMap?.optin) }

            val notificationsOn = widgetSession.studyNotificationsEnabled
            // Read again at every return: the phone's own switch may have changed meanwhile.
            val phoneShowsReminders = remember(widgetForegroundTick) { StudyNotifications.canPost(context) }
            LaunchedEffect(widgetForegroundTick) {
                val requestedEpoch = studyPermissionEpoch
                if (requestedEpoch != null && StudyNotifications.canPost(context)) {
                    studyPermissionEpoch = null
                    settingsViewModel.setStudyNotifications(true, requestedEpoch)
                }
            }
            LaunchedEffect(widgetSession.epoch, widgetSession.linked, notificationPrimerSeen, asksKnown, freshMap?.optin == null) {
                if (widgetSession.linked && !notificationPrimerSeen && asksKnown && freshMap?.optin == null) {
                    app.appSettings.setNotificationPrimerSeen()
                    if (notificationsOn && android.os.Build.VERSION.SDK_INT >= 33 &&
                        !StudyNotifications.canPost(context)) {
                        studyPermissionEpoch = widgetSession.epoch
                        switchAskedAt = 0L
                        notificationPermission.launch(android.Manifest.permission.POST_NOTIFICATIONS)
                    }
                }
            }
            LaunchedEffect(widgetSession.reminderEnabled) {
                when (widgetSession.reminderEnabled) {
                    true -> if (StudyNotifications.canPost(context)) {
                        StudyReminderScheduler.schedule(context)
                    }
                    false -> {
                        StudyReminderScheduler.cancel(context)
                        StudyNotifications.cancelReminder(context)
                    }
                }
                // Token registration is app-wide: updates and payments still
                // need FCM even when the local study reminder is off.
                app.paymentDecisionMonitor.syncRegistration()
                app.paymentDecisionMonitor.syncPreferences()
            }

            val toggleLocalReminder: (Boolean) -> Unit = { enabled ->
                val permission = StudyNotifications.permission(
                    context,
                    askedBefore = notificationWindowSeen != false || context.refusedNotifications(),
                )
                studyPermissionEpoch = widgetSession.epoch.takeIf { enabled }
                when (ReminderSwitchStep.of(enabled, permission)) {
                    ReminderSwitchStep.SAVE -> {
                        studyPermissionEpoch = null
                        settingsViewModel.setStudyNotifications(enabled, widgetSession.epoch)
                    }
                    ReminderSwitchStep.ASK -> {
                        switchAskedAt = android.os.SystemClock.elapsedRealtime()
                        notificationPermission.launch(android.Manifest.permission.POST_NOTIFICATIONS)
                    }
                    ReminderSwitchStep.PHONE_SETTINGS -> StudyNotifications.openSettings(context)
                }
            }

            var checkoutVisible by rememberSaveable { mutableStateOf(false) }
            var checkoutOrigin by rememberSaveable { mutableStateOf("course_limit") }
            var expirySheetToken by remember(sessionOwner) { mutableStateOf<String?>(null) }
            // Same-package Direct -> Play updates can restore a saved checkout.
            // Play must render the app immediately and clear that obsolete state.
            LaunchedEffect(Unit) {
                if (!BuildConfig.EXTERNAL_CHECKOUT_ENABLED) checkoutVisible = false
            }
            // A trial or an admin-approved payment changes every section's
            // access. Re-read spent sections when the server confirms it.
            val accessActive = profileState.trial?.active == true ||
                profileState.profile?.subscription?.isPaid == true
            val limitGate = rememberLimitGate(
                repository = app.featureRepository,
                viewModelStoreOwner = sessionOwner,
                supportUrl = profileState.profile?.supportUrl.orEmpty(),
                isRefreshing = courseState.isLoading || profileState.isLoading || websiteOpening,
                onRefreshAccess = {
                    courseViewModel.load()
                    profileViewModel.load()
                    voiceViewModel.refreshStatusIfLoaded()
                },
                onOpenSubscription = { origin ->
                    checkoutOrigin = origin
                    checkoutVisible = true
                },
                // Whether this account may still take the free week is the
                // server's answer, read once here and shown everywhere — the
                // same way the Mini App reads it once and uses it on the
                // paywall, the profile and after onboarding.
                trialEligible = profileState.trial?.eligible == true,
                trialStarting = profileState.trialStarting,
                trialError = profileState.trialError,
                onStartTrial = { door -> profileViewModel.startTrial(door) },
                accessActive = accessActive,
                accessUntil = profileState.trial?.takeIf { it.active }?.endsAt,
                proInBrowser = courseState.map?.proInBrowser == true,
                onOpenProInBrowser = { openWithAccount(com.pomp.hskai.core.auth.PRO_IN_BROWSER_URL) },
                onLimitPresented = {
                    limitOverlayVisible = true
                    if (!adsUnlockedAfterLimit) {
                        scope.launch { app.appSettings.unlockAdsAfterLimit() }
                    }
                },
                onLimitDismissed = { limitOverlayVisible = false },
            )

            // Recheck a short server-owned access period once at its end.
            // The existing foreground refresh remains the fallback if hidden/offline.
            val shortAccess = profileState.profile?.subscription
            LaunchedEffect(shortAccess?.until, shortAccess?.status, offline) {
                if (offline) return@LaunchedEffect
                awaitShortAccessEnd(shortAccess?.status, shortAccess?.until)
                if (widgetLifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.STARTED)) {
                    courseViewModel.load()
                    profileViewModel.load()
                }
            }
            var accessWasActive by remember { mutableStateOf<Boolean?>(null) }
            LaunchedEffect(accessActive) {
                val previous = accessWasActive
                accessWasActive = accessActive
                if (previous == false && accessActive) {
                    courseViewModel.load()
                    voiceViewModel.refreshStatusIfLoaded()
                    // Limit bloki O'ZI yo'qolishi kerak. Aks holda odam
                    // "7 kun bepul" ni bosgandan keyin ham o'sha oynani
                    // ko'rib turadi va tugma ishlamagandek tuyuladi.
                    practiceViewModel.onAccessChanged()
                }
            }

            val dailyGoal by app.appSettings.dailyGoal
                .collectAsStateWithLifecycle(initialValue = DailyGoal.DEFAULT)
            // AI Voice V8 settings sheet; defaults match the PWA's switches.
            val voiceV8Pinyin by app.appSettings.voiceV8Pinyin
                .collectAsStateWithLifecycle(initialValue = false)
            val voiceV8Translation by app.appSettings.voiceV8Translation
                .collectAsStateWithLifecycle(initialValue = true)
            val voiceV8Backdrop by app.appSettings.voiceV8Backdrop
                .collectAsStateWithLifecycle(initialValue = true)
            // The open V8 conversation's topic; null while it is closed.
            var voiceV8Topic by rememberSaveable { mutableStateOf<String?>(null) }
            // Ads are a post-limit experience. A new learner gets the product
            // first; only after a real limit screen has appeared once may the
            // existing server-controlled ad placements start requesting ads.
            LaunchedEffect(
                onboardingState.completed,
                notificationPrimerSeen,
                widgetSession.reminderEnabled,
                optin?.open,
                adsUnlockedAfterLimit,
                limitOverlayVisible,
                courseState.map?.hsk30?.promo?.eligible,
                courseState.isClaimingHsk30Promo,
                courseState.hsk30PromoVisible,
                expirySheetToken,
            ) {
                if (
                    !screenCenterAdAsked && expirySheetToken == null &&
                    adsUnlockedAfterLimit &&
                    !limitOverlayVisible &&
                    courseState.map?.hsk30?.promo?.eligible != true &&
                    !courseState.isClaimingHsk30Promo &&
                    !courseState.hsk30PromoVisible &&
                    onboardingState.completed &&
                    (notificationPrimerSeen || widgetSession.reminderEnabled || optin?.open == true)
                ) {
                    screenCenterAdAsked = true
                    delay(SCREEN_CENTER_AD_DELAY_MS)
                    if (adRequest == null && !limitOverlayVisible && expirySheetToken == null &&
                        courseState.map?.hsk30?.promo?.eligible != true &&
                        !courseState.isClaimingHsk30Promo && !courseState.hsk30PromoVisible
                    ) {
                        adRequest = AdRequest(placement = AdViewModel.PLACEMENT_SCREEN_CENTER)
                    }
                }
            }
            var goalPickerOpen by remember { mutableStateOf(false) }
            var practiceRequest by remember { mutableStateOf<PracticeRequest?>(null) }
            // Quests hub Stage 1: how Practice was reached, for the opened section's record.
            var practiceEntry by remember { mutableStateOf(PracticeEntry.TAB) }
            var openDrill by remember { mutableStateOf<DrillLaunch?>(null) }
            var openChallenge by remember { mutableStateOf<ChallengeDto?>(null) }
            var ratingChallengesOpen by rememberSaveable { mutableStateOf(false) }
            var ratingUserOpen by remember { mutableStateOf<RatingEntryDto?>(null) }
            val tabsState = rememberSaveableStateHolder()
            var selectedTab by remember { mutableStateOf(MainTab.COURSE) }
            // This flag is only valid while Profile is mounted. Do not restore it
            // if Activity recreation returns to the Course tab instead.
            var profileSettingsOpen by remember { mutableStateOf(false) }
            val bugReportRootView = LocalView.current
            // Start the sensor only after the saved preference has loaded, so a
            // previously disabled gesture cannot briefly activate at app startup.
            val shakeToReportEnabled by app.appSettings.shakeToReport
                .collectAsStateWithLifecycle(initialValue = false)
            var bugReportOpen by remember { mutableStateOf(false) }
            var bugReportIntroVisible by remember { mutableStateOf(false) }
            var bugReportCapturing by remember { mutableStateOf(false) }
            var introCaptureGeneration by remember { mutableStateOf(0) }
            var bugReportScreenshot by remember { mutableStateOf<Bitmap?>(null) }
            var bugReportSource by remember { mutableStateOf("") }

            // Opening the Settings entry goes directly to the form, but a
            // shake must first show the compact confirmation bottom sheet.
            val openBugReport: (Bitmap?) -> Unit = { settingsSnapshot ->
                if (!bugReportOpen && !bugReportIntroVisible && !bugReportCapturing) {
                    bugReportCapturing = true
                    scope.launch {
                        bugReportSource = selectedTab.name.lowercase()
                        bugReportScreenshot = settingsSnapshot
                            ?: captureReportScreen(bugReportRootView)
                        bugReportCapturing = false
                        bugReportOpen = true
                    }
                }
            }
            ShakeToReport(
                enabled = shakeToReportEnabled &&
                    !bugReportOpen && !bugReportIntroVisible && !bugReportCapturing,
                onShake = {
                    if (!bugReportOpen && !bugReportIntroVisible && !bugReportCapturing) {
                        // Present the FIRST sheet immediately. Keep it in place
                        // while screenshot capture loads instead of leaving the
                        // app unresponsive for up to the PixelCopy timeout.
                        bugReportSource = selectedTab.name.lowercase()
                        bugReportCapturing = true
                        bugReportIntroVisible = true
                        introCaptureGeneration += 1
                        val captureGeneration = introCaptureGeneration
                        scope.launch {
                            // PixelCopy targets the Activity window, not the
                            // sheet's separate window, so the overlay stays
                            // outside the captured image.
                            val snapshot = captureReportScreen(bugReportRootView)
                            if (bugReportIntroVisible &&
                                captureGeneration == introCaptureGeneration) {
                                bugReportScreenshot = snapshot
                                bugReportCapturing = false
                            }
                        }
                    }
                },
            )

            LaunchedEffect(selectedTab, offline, hasFriends) {
                // The number of requests on the Rating toolbar and in the profile.
                if (hasFriends && !offline && (selectedTab == MainTab.RATING || selectedTab == MainTab.PROFILE)) {
                    friendsViewModel.ensureLoaded()
                }
            }
            // Course refreshes server flags on return; secondary tabs keep
            // their existing lazy-load policy.
            LaunchedEffect(
                selectedTab,
                offline,
                courseState.map?.level,
                courseState.map?.hsk30?.access?.allowed,
                state.account.level,
            ) {
                if (offline) return@LaunchedEffect
                when (selectedTab) {
                    MainTab.COURSE -> courseViewModel.refreshOnShow()
                    MainTab.PRACTICE -> {
                        val level = (courseState.map?.level ?: state.account.level).trim().lowercase()
                        val hsk30Locked = level.startsWith("nhsk") && courseState.map?.hsk30?.access?.allowed != true
                        if (!hsk30Locked) practiceViewModel.ensureMistakesLoaded()
                    }
                    MainTab.VOICE -> voiceViewModel.ensureStatusLoaded()
                    MainTab.RATING -> ratingViewModel.ensureLoaded()
                    else -> Unit
                }
            }

            var openLesson by remember { mutableStateOf<LessonLaunch?>(null) }
            var skipTestLesson by remember { mutableStateOf<CourseLesson?>(null) }
            // After a completed part: waits for the refreshed map, then shows
            // the next part's sheet (PWA `openLessonSheet`) on the course map.
            var pendingNextPart by remember { mutableStateOf<NextPartOffer?>(null) }
            var nextPartSheet by remember { mutableStateOf<NextPartOffer?>(null) }
            LaunchedEffect(courseState.completedTrackSwitch) {
                if (courseState.completedTrackSwitch == null) return@LaunchedEffect
                openLesson = null
                practiceRequest = null
                openDrill = null
                skipTestLesson = null
                pendingNextPart = null
                nextPartSheet = null
                phrasebookOpen = false
                dictionaryOpen = false
                openChallenge = null
                ratingUserOpen = null
                ratingChallengesOpen = false
                inboxOpen = false
                questsOpen = false
                streakOpen = false
                checkoutVisible = false
                adRequest = null
                limitOverlayVisible = false
                selectedTab = MainTab.COURSE
                profileViewModel.load()
                courseViewModel.consumeTrackSwitchCompletion()
            }
            LaunchedEffect(courseState.map?.level, courseState.isStale) {
                val level = courseState.map?.level ?: return@LaunchedEffect
                if (courseState.isStale) return@LaunchedEffect
                practiceViewModel.onCourseChanged(level)
                voiceViewModel.onCourseChanged(level)
            }
            var hsk30PaymentRejectionVisible by remember { mutableStateOf(false) }
            LaunchedEffect(courseViewModel) {
                app.paymentDecisionMonitor.inAppPaymentDecisions.collect { decision ->
                    if (decision.deviceId != app.paymentDecisionMonitor.currentDeviceId()) return@collect
                    courseViewModel.load()
                    profileViewModel.load()
                    onboardingViewModel.loadStatus(showSplash = false)
                    voiceViewModel.refreshStatusIfLoaded()
                    practiceViewModel.onAccessChanged()
                    if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED &&
                        decision.planType == "hsk30_unlock" && decision.status == "rejected") {
                        hsk30PaymentRejectionVisible = true
                    }
                }
            }
            var onboardingAutoStartHandled by rememberSaveable { mutableStateOf(false) }
            val deepLinkRefreshGate = remember { DeepLinkRefreshGate() }
            val currentLevel = courseState.map?.level ?: state.account.level
            var feedbackPreviousTab by remember { mutableStateOf(selectedTab) }
            LaunchedEffect(selectedTab) {
                val previous = feedbackPreviousTab
                feedbackPreviousTab = selectedTab
                if (previous != selectedTab && !offline) when (previous) {
                    MainTab.PRACTICE -> activityFeedback.prepare("practice", currentLevel)
                    MainTab.VOICE -> activityFeedback.prepare("voice", currentLevel)
                    else -> Unit
                }
            }
            LaunchedEffect(onboardingState.completed) {
                val activity = context.authActivity()
                if (onboardingState.completed && activity?.intent?.getStringExtra("hsk_feedback_context") == "foundation") {
                    activity.intent.removeExtra("hsk_feedback_context")
                    activityFeedback.prepare("foundation", currentLevel)
                }
            }
            LaunchedEffect(feedbackState.completed) {
                if (feedbackState.completed) { profileViewModel.load(); courseViewModel.load() }
            }
            if (openLesson == null && adRequest == null && !checkoutVisible && nextPartSheet == null)
                com.pomp.hskai.feature.feedback.ActivityFeedbackDialog(feedbackState, activityFeedback::answer,
                    activityFeedback::next, activityFeedback::back, activityFeedback::close)

            // Resolve a completed part once the lesson-end ad is gone and the
            // refreshed server map is in: the next part opens as a sheet only
            // when the server already shows it current and open. Otherwise the
            // learner stays on the map and the usual lesson feedback follows.
            // A chest the lesson has earned opens first, one after one lesson.
            LaunchedEffect(pendingNextPart, courseState.map, courseState.isRefreshing, adRequest, courseState.chestOnScreen) {
                val pending = pendingNextPart ?: return@LaunchedEffect
                if (adRequest != null || courseState.isRefreshing || courseState.chestOnScreen) return@LaunchedEffect
                if (!pending.chestAsked) {
                    pendingNextPart = pending.copy(chestAsked = true)
                    if (!offline) courseViewModel.openEarnedChest()
                    return@LaunchedEffect
                }
                pendingNextPart = null
                val map = courseState.map?.takeIf { !courseState.isStale && it.level == pending.level }
                val next = map?.lessons?.firstOrNull { it.order == pending.finishedOrder + 1 }
                if (!offline && next != null &&
                    next.status == com.pomp.hskai.domain.model.LessonStatus.CURRENT &&
                    (next.access == LessonAccess.Open || next.access == LessonAccess.HalfPreview)
                ) {
                    nextPartSheet = pending.copy(next = next)
                } else {
                    activityFeedback.prepare("lesson", pending.level, pending.finishedOrder)
                }
            }

            val currentLanguage = state.account.language.backendCode
            LaunchedEffect(selectedTab, voiceViewModel) {
                if (selectedTab != MainTab.VOICE) voiceV8Topic = null
                val voice = voiceViewModel.state.value
                if (selectedTab != MainTab.VOICE && (voice.hasSession || voice.isStarting)) {
                    voiceViewModel.endSession()
                }
            }

            fun hsk30ContentLocked(): Boolean {
                val level = (courseState.map?.level ?: state.account.level).trim().lowercase()
                return level.startsWith("nhsk") && courseState.map?.hsk30?.access?.allowed != true
            }

            fun openHsk30ContentGate() {
                val hsk30 = courseState.map?.hsk30
                if (
                    hsk30 == null || !hsk30.paymentEnabled || hsk30.priceTjs <= 0 ||
                    hsk30.priceDisplay.isBlank()
                ) {
                    android.widget.Toast.makeText(
                        context,
                        R.string.hsk30_unlock_unavailable,
                        android.widget.Toast.LENGTH_SHORT,
                    ).show()
                    return
                }
                if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
                    checkoutOrigin = "hsk30_content"
                    checkoutVisible = true
                } else {
                    android.widget.Toast.makeText(
                        context,
                        R.string.hsk30_unlock_unavailable,
                        android.widget.Toast.LENGTH_SHORT,
                    ).show()
                }
            }

            fun openPracticeTab(entry: PracticeEntry = PracticeEntry.TAB) {
                practiceEntry = entry
                selectedTab = MainTab.PRACTICE
            }

            fun practiceOpened(section: PracticeSection, entry: PracticeEntry? = null) {
                // A pending request opened it from outside; otherwise its row was tapped.
                val from = entry ?: if (practiceRequest != null) practiceEntry else PracticeEntry.HUB
                app.applicationScope.launch { app.widgetCoordinator.event(practiceOpenEvent(section, from)) }
            }
            LaunchedEffect(selectedTab) {
                // A request goes straight to its section, so the home was not opened.
                if (selectedTab == MainTab.PRACTICE && practiceRequest == null && !hsk30ContentLocked()) {
                    practiceOpened(PracticeSection.HUB, practiceEntry)
                }
                if (selectedTab != MainTab.PRACTICE) practiceEntry = PracticeEntry.TAB
            }
            LaunchedEffect(questsOpen) {
                if (questsOpen) practiceOpened(PracticeSection.QUESTS, PracticeEntry.COURSE)
            }
            val friendsShown = hasFriends && selectedTab == MainTab.RATING && ratingState.tab == RatingTab.FRIENDS
            LaunchedEffect(friendsShown) {
                if (friendsShown) practiceOpened(PracticeSection.FRIENDS, PracticeEntry.OTHER)
            }

            // Lessons report progress to the server, so offline they say so
            // instead of opening.
            val lessonNeedsInternet = {
                android.widget.Toast.makeText(context, R.string.offline_lesson, android.widget.Toast.LENGTH_SHORT).show()
            }

            fun launchLesson(lesson: CourseLesson) {
                if (offline) {
                    lessonNeedsInternet()
                    return
                }
                if (hsk30ContentLocked()) {
                    openHsk30ContentGate()
                    return
                }
                openLesson = LessonLaunch(
                    lesson = lesson,
                    attemptKey = UUID.randomUUID().toString(),
                )
            }

            // Both HSK tracks enter the verified first lesson directly after
            // onboarding. Notification/widget prompts are deferred until exit.
            // Beginner learners still pass through the required Starter 0.
            LaunchedEffect(
                onboardingState.launch,
                onboardingState.completed,
                courseState.map,
                offline,
            ) {
                val onboardingLaunch = onboardingState.launch ?: return@LaunchedEffect
                if (!onboardingState.completed || onboardingAutoStartHandled || offline) return@LaunchedEffect
                val map = courseState.map ?: return@LaunchedEffect
                if (courseState.isStale) return@LaunchedEffect
                val launchLevel = onboardingLaunch.level.trim().lowercase()
                if (launchLevel.isNotBlank() && map.level.trim().lowercase() != launchLevel) {
                    return@LaunchedEffect
                }

                if (onboardingLaunch.placement || onboardingLaunch.reviewOnly ||
                    (launchLevel.startsWith("nhsk") && map.hsk30?.access?.allowed != true)
                ) {
                    onboardingAutoStartHandled = true
                    onboardingFirstLessonFinished = true
                    return@LaunchedEffect
                }
                if (onboardingLaunch.foundationRequired || map.foundation?.mustComeFirst == true) {
                    onboardingAutoStartHandled = true
                    onboardingFirstLessonFinished = true
                    context.startActivity(FoundationActivity.intent(context, map.cardShell))
                    return@LaunchedEffect
                }

                val requestedOrder = onboardingLaunch.lesson?.takeIf { it > 0 }
                    ?: map.currentLesson?.order
                val candidate = requestedOrder?.let { order ->
                    map.lessons.firstOrNull {
                        it.order == order && it.status == com.pomp.hskai.domain.model.LessonStatus.CURRENT
                    }
                } ?: map.currentLesson?.takeIf {
                    it.status == com.pomp.hskai.domain.model.LessonStatus.CURRENT
                }
                onboardingAutoStartHandled = true
                if (candidate != null &&
                    (candidate.access == LessonAccess.Open ||
                     candidate.access == LessonAccess.HalfPreview)
                ) {
                    launchLesson(candidate)
                } else {
                    onboardingFirstLessonFinished = true // keep normal locked/empty map fallback
                }
            }

            fun launchDrill(mode: DrillMode) {
                if (hsk30ContentLocked()) {
                    openHsk30ContentGate()
                    return
                }
                // A drill is an attempt, not a reusable destination. A fresh
                // key prevents a completed/result state from surviving into
                // another mode or into a later run of the same mode.
                if (openDrill == null) practiceOpened(mode.section)
                openDrill = DrillLaunch(mode = mode)
            }

            // The streak journey's own button: Starter 0 for a beginner who has not
            // passed it, else the lesson the learner is at.
            fun studyFromStreak() {
                val map = courseState.map ?: return
                val foundation = map.foundation.takeIf { map.level.equals("hsk1", ignoreCase = true) && it?.mustComeFirst == true }
                val lesson = map.currentLesson
                when {
                    foundation != null -> context.startActivity(FoundationActivity.intent(context, map.cardShell))
                    lesson != null && (lesson.access == LessonAccess.Open || lesson.access == LessonAccess.HalfPreview) -> launchLesson(lesson)
                    lesson != null && hsk30ContentLocked() -> openHsk30ContentGate()
                }
            }

            // A daily-plan step opens the same screen its Mini App counterpart
            // does (`TODAY_TASK_ACTION` / `TODAY_SKILL_ACTION` in course-v3).
            fun openTodayTask(task: TodayTask) {
                when (task.type) {
                    "continue_lesson" -> courseState.map?.currentLesson?.let { lesson ->
                        if (
                            lesson.access == LessonAccess.Open ||
                            lesson.access == LessonAccess.HalfPreview
                        ) {
                            launchLesson(lesson)
                        } else if (hsk30ContentLocked()) {
                            openHsk30ContentGate()
                        }
                    }

                    "mistake_review" -> {
                        practiceRequest = PracticeRequest.MISTAKES
                        openPracticeTab(PracticeEntry.COURSE)
                    }

                    "mock_exam" -> {
                        practiceRequest = PracticeRequest.TESTS
                        openPracticeTab(PracticeEntry.COURSE)
                    }

                    "skill_drill" -> {
                        practiceRequest = if (task.skill == "pronunciation") {
                            PracticeRequest.PRONUNCIATION
                        } else {
                            PracticeRequest.RECOGNITION
                        }
                        openPracticeTab(PracticeEntry.COURSE)
                    }

                    "voice_dialog" -> {
                        // The plan picks the role that fits the learner's goal;
                        // dropping it would always open the same partner.
                        task.role?.takeIf { it.isNotBlank() }?.let(voiceViewModel::selectRole)
                        selectedTab = MainTab.VOICE
                    }
                }
            }

            LaunchedEffect(requestedDestination, onboardingState.completed, offline) {
                if (offline) {
                    // Nothing behind a link can be checked with the server now.
                    // Show its section and drop it, so it cannot open a lesson
                    // on its own later.
                    val request = requestedDestination ?: return@LaunchedEffect
                    phrasebookOpen = false
                    dictionaryOpen = false
                    selectedTab = request.destination.toTab() ?: selectedTab
                    onDestinationConsumed()
                    return@LaunchedEffect
                }
                if (!onboardingState.completed) return@LaunchedEffect
                val request = requestedDestination ?: return@LaunchedEffect
                if (request.keepsOpenLesson(lessonOpen = openLesson != null)) {
                    // Home presence: a widget or a reminder only brings the open lesson back.
                    onDestinationConsumed()
                    return@LaunchedEffect
                }
                val destination = request.destination
                // Assistant actions enter through the same server-authorized deep-link path.
                openLesson = null
                openDrill = null
                openChallenge = null
                ratingChallengesOpen = false
                inboxOpen = false
                questsOpen = false
                streakOpen = false
                ratingUserOpen = null
                phrasebookOpen = false
                dictionaryOpen = false
                val destinationTab = destination.toTab()
                selectedTab = destinationTab ?: selectedTab
                updateNoticeOpen = false
                when (destination) {
                    AppDestination.Update -> {
                        updateNoticeOpen = true
                        onDestinationConsumed()
                    }
                    AppDestination.CurrentLesson,
                    is AppDestination.Lesson,
                    -> {
                        // Every entry gets a NEW server check, even if an older map looked fresh.
                        // A failure is consumed on Kurs, never left queued to open later unexpectedly.
                        val epoch = app.widgetStore.read().epoch
                        val fresh = (app.courseRepository.courseMap() as? com.pomp.hskai.core.network.ApiResult.Success)?.value
                        val map = fresh?.takeUnless { it.isStale }?.map
                        if (fresh != null) app.widgetCoordinator.publishForeground(fresh, epoch)
                        if (map == null || map.foundation?.mustComeFirst == true) {
                            courseViewModel.load()
                            onDestinationConsumed()
                            return@LaunchedEffect
                        }
                        val candidate = when (destination) {
                            AppDestination.CurrentLesson -> map.currentLesson
                            is AppDestination.Lesson -> map.lessons.firstOrNull {
                                it.order == destination.order
                            }
                            else -> null
                        }
                        if (
                            candidate?.access == LessonAccess.Open ||
                            candidate?.access == LessonAccess.HalfPreview
                        ) {
                            launchLesson(candidate)
                        }
                        onDestinationConsumed()
                    }
                    AppDestination.WidgetSetup -> {
                        widgetPromptFromOnboarding = false
                        scope.launch {
                            app.widgetStore.markInstallPromptShown(LocalDate.now().toString())
                        }
                        widgetSetupOpen = true
                        onDestinationConsumed()
                    }
                    AppDestination.Subscription -> {
                        if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
                            checkoutOrigin = ""
                            checkoutVisible = true
                        }
                        // In the Play build toTab() opens Profile: there is no
                        // external checkout or payment CTA in that binary.
                        onDestinationConsumed()
                    }
                    is AppDestination.Friend -> {
                        deepLinkRefreshGate.reset()
                        ratingViewModel.selectTab(RatingTab.FRIENDS)
                        friendsViewModel.openCode(destination.code)
                        onDestinationConsumed()
                    }
                    // `toTab()` above has already moved to Mashq; this opens the
                    // named tool inside it, which the link used to lose.
                    is AppDestination.Practice -> {
                        // Reset kept from the `else` branch this used to fall
                        // into, so a later lesson link can still claim the gate.
                        deepLinkRefreshGate.reset()
                        practiceEntry = PracticeEntry.LINK
                        practiceRequest = destination.tool?.toRequest()
                        onDestinationConsumed()
                    }
                    else -> {
                        deepLinkRefreshGate.reset()
                        onDestinationConsumed()
                    }
                }
            }

            val signOut: (Boolean) -> Unit = { unlink ->
                scope.launch {
                    authRepository.logout(unlinkDevice = unlink)
                    app.clearLocalData()
                }
            }

            // A quest chest opens over whatever asked for it: the plan card or the Quests page.
            courseState.questOpening?.let { opening ->
                QuestOpeningDialog(opening, onContinue = courseViewModel::continueQuestOpening, myAvatarKey = profileState.profile?.user?.avatarKey.orEmpty())
            }
            courseState.questBegan?.let { friend ->
                QuestBeganDialog(friend, myAvatarKey = profileState.profile?.user?.avatarKey.orEmpty(), onContinue = courseViewModel::questBeganSeen)
            }
            val questCues = rememberHskCues()
            LaunchedEffect(courseState.questNotice) {
                val notice = courseState.questNotice ?: return@LaunchedEffect
                if (notice != R.string.hsk_course_quests_friend_not_now) questCues.play(HskMoment.ASK)
                android.widget.Toast.makeText(context, notice, android.widget.Toast.LENGTH_SHORT).show()
                courseViewModel.questNoticeShown()
            }
            LaunchedEffect(courseState.questError) {
                val error = courseState.questError ?: return@LaunchedEffect
                android.widget.Toast.makeText(context, error.messageRes, android.widget.Toast.LENGTH_LONG).show()
                courseViewModel.consumeQuestError()
            }

            val launch = openLesson
            if (updateNoticeOpen) {
                UpdateNoticeScreen(onClose = { updateNoticeOpen = false })
            } else if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED && checkoutVisible) {
                SubscriptionCheckoutHost(
                    repository = app.featureRepository,
                    viewModelStoreOwner = sessionOwner,
                    origin = checkoutOrigin,
                    onClose = {
                        checkoutVisible = false
                        onboardingViewModel.loadStatus(showSplash = false)
                        profileViewModel.load()
                        courseViewModel.load()
                        voiceViewModel.refreshStatusIfLoaded()
                        practiceViewModel.onAccessChanged()
                    },
                )
            } else if (onboardingState.loading && !onboardingUnknown) {
                LaunchWaitScreen()
            } else if (!onboardingState.completed && !onboardingUnknown) {
                if (onboardingState.ui.liEnabled) {
                    com.pomp.hskai.feature.onboarding.LiOnboardingChoices(
                        state = onboardingState.ui, profile = profileState,
                        onGoal = onboardingViewModel::selectGoal,
                        onTrack = onboardingViewModel::selectTrack,
                        onLevel = onboardingViewModel::selectLevel,
                        onMinutes = onboardingViewModel::selectDailyMinutes,
                        onFocus = onboardingViewModel::selectFocus,
                        onStreak = onboardingViewModel::selectStreak,
                        onBack = onboardingViewModel::back,
                        onNext = { onboardingViewModel.next { localeHost.onboardingAsks(optin) } },
                        onFinish = onboardingViewModel::finishIntro,
                        onTrial = profileViewModel::startTrial,
                        onRetryTrial = profileViewModel::loadTrial,
                    )
                } else OnboardingScreen(
                    language = currentLanguage,
                    state = onboardingState.ui,
                    onTrackSelected = onboardingViewModel::selectTrack,
                    onLevelSelected = onboardingViewModel::selectLevel,
                    onGoalSelected = onboardingViewModel::selectGoal,
                    onBack = onboardingViewModel::back,
                    onNext = onboardingViewModel::next,
                )
            } else if (ratingChallengesOpen && openChallenge == null) {
                RatingChallengesScreen(
                    state = ratingState,
                    onRespond = ratingViewModel::respond,
                    onStartChallenge = { duel -> openChallenge = duel },
                    onBack = { ratingChallengesOpen = false },
                    onRetry = ratingViewModel::loadChallenges,
                )
            } else if (ratingUserOpen != null) {
                RatingUserScreen(
                    user = checkNotNull(ratingUserOpen).placedIn(ratingState.rating),
                    league = ratingState.rating?.league.orEmpty(),
                    currentWeeklyXp = ratingState.rating?.weeklyXp ?: 0,
                    isChallengeBusy = ratingState.isChallengeBusy,
                    challengeDelivery = ratingState.challengeDelivery,
                    challengeError = ratingState.challengeError,
                    onChallenge = { ref ->
                        ratingViewModel.challenge(ref, currentLevel, currentLanguage)
                    },
                    onMessage = { username ->
                        openExternal(context, "https://t.me/${username.trim().lstripAt()}")
                    },
                    onBack = {
                        ratingViewModel.clearChallengeFeedback()
                        ratingUserOpen = null
                    },
                    friends = friendsState.takeIf { hasFriends },
                    friendsActions = friendsViewModel,
                )
            } else if (inboxOpen && openChallenge == null) {
                InboxScreen(
                    state = inboxState,
                    listState = inboxListState,
                    onBack = { inboxOpen = false },
                    onRetry = inboxViewModel::load,
                    onOpenChallenges = {
                        ratingViewModel.loadChallenges()
                        ratingChallengesOpen = true
                    },
                    onAction = { action ->
                        inboxOpen = false
                        when (action) {
                            "course" -> selectedTab = MainTab.COURSE
                            "rating" -> selectedTab = MainTab.RATING
                            "quests" -> {
                                selectedTab = MainTab.COURSE
                                courseViewModel.load()
                                questsOpen = courseState.map?.quests != null
                            }
                            "friends" -> {
                                ratingViewModel.selectTab(RatingTab.FRIENDS)
                                selectedTab = MainTab.RATING
                            }
                            "profile" -> selectedTab = MainTab.PROFILE
                            "subscription", "hsk30_subscription" -> if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
                                checkoutOrigin = if (action == "hsk30_subscription") "hsk30_content" else "profile_subscription"
                                checkoutVisible = true
                            }
                        }
                    },
                )
            } else if (streakOpen && openChallenge == null && courseState.map != null) {
                StreakWindow(
                    progress = courseState.map!!.progress,
                    loadMonth = { month -> (app.streakMonthRepository.load(month) as? ApiResult.Success)?.value },
                    saveGoal = app.studyPreferencesRepository::setStreakGoal,
                    onGoalSaved = courseViewModel::load,
                    onStudy = {
                        streakOpen = false
                        selectedTab = MainTab.COURSE
                        studyFromStreak()
                    },
                    onBack = { streakOpen = false },
                )
            } else if (questsOpen && openChallenge == null) {
                QuestsScreen(
                    state = courseState,
                    onOpenWeekChest = courseViewModel::openWeekChest,
                    onRefresh = courseViewModel::load,
                    onBack = { questsOpen = false },
                    seen = courseViewModel.questsSeen,
                    friends = courseViewModel,
                    myAvatarKey = profileState.profile?.user?.avatarKey.orEmpty(),
                )
            } else if (openChallenge != null) {
                val duel = openChallenge!!
                val challengeViewModel: ChallengeRunViewModel = viewModel(
                    key = "challenge-${duel.id}",
                    viewModelStoreOwner = sessionOwner,
                    factory = ChallengeRunViewModel.Factory(
                        repository = app.featureRepository,
                        challengeId = duel.id,
                    ),
                )
                val challengeState by challengeViewModel.state.collectAsStateWithLifecycle()
                ChallengeRunScreen(
                    state = challengeState,
                    opponentName = duel.otherUser.name,
                    onSelect = challengeViewModel::select,
                    onAdvance = challengeViewModel::advance,
                    onRetry = challengeViewModel::load,
                    onClose = {
                        openChallenge = null
                        ratingViewModel.load()
                    },
                )
            } else if (openDrill != null) {
                val drill = openDrill!!
                val mode = drill.mode
                val drillViewModel: WordDrillViewModel = viewModel(
                    key = drill.viewModelKey,
                    viewModelStoreOwner = sessionOwner,
                    factory = WordDrillViewModel.Factory(
                        repository = app.featureRepository,
                        dictionary = app.dictionaryRepository,
                        recorder = app.voiceRecorder,
                        mode = mode,
                        level = currentLevel,
                        language = state.account.language,
                    ),
                )
                val drillState by drillViewModel.state.collectAsStateWithLifecycle()
                // Mashq ichida turib trial olingan bo'lsa ham blok yopilsin.
                LaunchedEffect(accessActive) {
                    if (accessActive) drillViewModel.onAccessChanged()
                }
                CompositionLocalProvider(LocalCardShell provides cardShell) { HoldCardShell(drillState.questions) {
                WordDrillScreen(
                    state = drillState,
                    limit = limitGate,
                    onChoose = drillViewModel::choose,
                    onSpeak = drillViewModel::speak,
                    onSkipSpoken = drillViewModel::skipSpoken,
                    onAdvance = drillViewModel::advance,
                    onRetry = { drillViewModel.load() },
                    onClose = {
                        openDrill = null
                        courseViewModel.load()
                    },
                )
                } }
            } else if (skipTestLesson != null) {
                // The skip test is its own screen, beside the lesson and the
                // drill rather than inside the map: it runs the lesson's own
                // cards, so it needs the whole window.
                val locked = checkNotNull(skipTestLesson)
                val skipTestViewModel: SkipTestViewModel = viewModel(
                    key = "skip-test-$currentLevel-${locked.order}",
                    viewModelStoreOwner = sessionOwner,
                    factory = SkipTestViewModel.Factory(
                        repository = app.courseRepository,
                        level = currentLevel,
                        language = state.account.language,
                    ),
                )
                val skipTestState by skipTestViewModel.state.collectAsStateWithLifecycle()
                DisposableEffect(skipTestViewModel) {
                    skipTestViewModel.beginAttempt()
                    onDispose { skipTestViewModel.endAttempt() }
                }
                val skipLimit = skipTestState.error as? ApiError.LimitReached
                if (skipLimit != null) {
                    // The allowance may have changed after the map was drawn.
                    // Use exactly the same channel-aware limit window as Course.
                    val deniedMap = remember(skipLimit) { courseState.map }
                    LaunchedEffect(courseState.map) {
                        val latest = courseState.map
                        if (latest !== deniedMap && latest?.lessonLimit?.blocksNewLesson == false) {
                            skipTestLesson = null
                        }
                    }
                    SectionLimitOverlay(
                        sectionTitle = stringResource(R.string.hsk_common_navigation_course),
                        sourceKey = "course_limit",
                        limit = limitGate,
                        reason = skipLimit.limitText ?: stringResource(R.string.limit_lesson_reason),
                        resetAt = skipLimit.resetAt,
                        onClose = {
                            skipTestLesson = null
                            courseViewModel.load()
                        },
                    )
                } else CompositionLocalProvider(LocalCardShell provides cardShell) { HoldCardShell(skipTestState.questions) { SkipTestScreen(
                    state = skipTestState,
                    pinyin = pinyin,
                    onStart = { skipTestViewModel.start(locked.order) },
                    onSelect = skipTestViewModel::select,
                    onAdvance = skipTestViewModel::advance,
                    onUnlock = { skipTestViewModel.unlock() },
                    onOpenLesson = {
                        // The server moved progress; the map has to be re-read
                        // before the lesson can be walked into.
                        skipTestLesson = null
                        courseViewModel.load()
                        launchLesson(locked)
                    },
                    onClose = {
                        skipTestLesson = null
                        if (skipTestState.unlocked) courseViewModel.load()
                    },
                ) } }
            } else if (phrasebookOpen) {
                ReadyPhrasesScreen(
                    language = currentLanguage,
                    settings = app.appSettings,
                    json = app.json,
                    onBack = { phrasebookOpen = false },
                )
            } else if (dictionaryOpen) {
                val dictionaryViewModel: DictionaryViewModel = viewModel(
                    key = "dictionary-${state.account.language.backendCode}",
                    viewModelStoreOwner = sessionOwner,
                    factory = DictionaryViewModel.Factory(
                        repository = app.dictionaryRepository,
                        courseRepository = app.courseRepository,
                        audioPlayer = app.lessonAudioPlayer,
                        language = state.account.language,
                        insights = app.dictionaryInsights,
                        readHistory = app.appSettings::dictionaryHistory,
                        writeHistory = app.appSettings::setDictionaryHistory,
                    ),
                )
                val dictionaryState by dictionaryViewModel.state.collectAsStateWithLifecycle()
                LaunchedEffect(dictionaryViewModel, currentLevel) {
                    dictionaryViewModel.setActiveCourseLevel(currentLevel)
                }
                DictionaryScreen(
                    state = dictionaryState,
                    actions = DictionaryActions(
                        onQueryChange = dictionaryViewModel::onQueryChange,
                        onVersionFilter = dictionaryViewModel::selectVersionFilter,
                        onLevelFilter = dictionaryViewModel::selectLevelFilter,
                        onRetry = dictionaryViewModel::load,
                        onOpenWord = dictionaryViewModel::openWord,
                        onOpenRecent = dictionaryViewModel::openRecent,
                        onCloseWord = dictionaryViewModel::closeWord,
                        onPreviousCharacter = dictionaryViewModel::previousCharacter,
                        onNextCharacter = dictionaryViewModel::nextCharacter,
                        onPlayStrokeOrder = dictionaryViewModel::playStrokeOrder,
                        onToggleStrokePlayback = dictionaryViewModel::toggleStrokePlayback,
                        onPauseStrokePlayback = dictionaryViewModel::pauseStrokePlayback,
                        onPreviousStroke = dictionaryViewModel::previousStroke,
                        onNextStroke = dictionaryViewModel::nextStroke,
                        onStrokeComplete = dictionaryViewModel::onStrokeComplete,
                        onStrokeAnimationFinished = dictionaryViewModel::onStrokeAnimationFinished,
                        onPlayAudio = dictionaryViewModel::playAudio,
                        onPreviousWord = dictionaryViewModel::previousWord,
                        onNextWord = dictionaryViewModel::nextWord,
                        onStartWriting = dictionaryViewModel::startWriting,
                        onCloseWriting = dictionaryViewModel::closeWriting,
                        onWritingDemoAgain = dictionaryViewModel::playWritingDemoAgain,
                        onBeginWriting = dictionaryViewModel::beginWriting,
                        onWritingStroke = dictionaryViewModel::submitWritingStroke,
                        onWritingHint = dictionaryViewModel::showWritingHint,
                        onRestartWritingRound = dictionaryViewModel::restartWritingRound,
                        onWriteAgain = dictionaryViewModel::writeAgain,
                        onWriteNextCharacter = dictionaryViewModel::writeNextCharacter,
                        onBack = { dictionaryOpen = false },
                    ),
                )
            } else if (launch != null) {
                CompositionLocalProvider(LocalCardShell provides cardShell) {
                LessonHost(
                    app = app,
                    viewModelStoreOwner = sessionOwner,
                    launch = launch,
                    level = courseState.map?.level.orEmpty(),
                    language = state.account.language,
                    pinyin = pinyin,
                    map = courseState.map,
                    limit = limitGate,
                    accessChanged = accessActive,
                    showTodayPlanHint = !courseState.isStale && courseState.map?.today?.tasks?.any {
                        it.type != "continue_lesson" && it.available && !it.done
                    } == true,
                    onExit = { completed, firstStudy ->
                        val finishedOrder = launch.lesson.order
                        // A completed part first offers the next part's sheet;
                        // its feedback prompt waits until that is resolved.
                        val rest = streakMomentEnvironment?.takeRest() == true
                        if (completed && !rest) pendingNextPart = NextPartOffer(currentLevel, finishedOrder)
                        openLesson = null
                        // The very first finished lesson ends with the day-1 streak
                        // alone; the widget offer waits for the next lesson's end.
                        if (onboardingState.launch != null && !firstStudy) onboardingFirstLessonFinished = true
                        courseViewModel.load()
                        if (completed && adsUnlockedAfterLimit) {
                            // The lesson-end placement joins the same product
                            // timing rule: no ad of any kind before the learner
                            // has encountered a real limit screen once.
                            adRequest = AdRequest(
                                placement = AdViewModel.PLACEMENT_LESSON_END,
                                lessonOrder = finishedOrder,
                            )
                        }
                    },
                )
                }
            } else {
                // The AI Voice V8 conversation takes the whole screen, as the
                // PWA page does: no tabs there, Back or Close leaves it.
                val voiceV8Open = selectedTab == MainTab.VOICE && voiceV8Topic != null
                val practiceImmersive = selectedTab == MainTab.PRACTICE && practiceState.isImmersive

                // Kurs is the home screen: back from any other tab lands on it,
                // and only back from Kurs leaves the app. Registered before the
                // tabs, so a tab's own back (a call, an open list) goes first.
                BackHandler(enabled = selectedTab != MainTab.COURSE) {
                    selectedTab = MainTab.COURSE
                }

                // NXT-001 3.4: a full-screen step (a drill, a rating profile, a
                // lesson, the dictionary) replaces the tabs; this keeps their
                // saved state (list scroll, an open group) for the way back.
                tabsState.SaveableStateProvider("main-tabs") { Box(Modifier.fillMaxSize()) {
                    MainScaffold(
                        selectedTab = selectedTab,
                        onTabSelected = {
                            when (it) {
                                MainTab.PRACTICE -> openPracticeTab()
                                MainTab.RATING -> {
                                    // The bottom Rating button is always the league entry.
                                    // Profile Friends is the separate referral entry.
                                    ratingViewModel.selectTab(RatingTab.LEAGUE)
                                    selectedTab = MainTab.RATING
                                }
                                else -> selectedTab = it
                            }
                        },
                        bottomBarVisible = !voiceV8Open && !practiceImmersive &&
                            !(selectedTab == MainTab.PROFILE && profileSettingsOpen),
                        topNotice = reconnect?.let { retry ->
                            { OfflineBanner(retrying = retry.retrying, onRetry = retry::retryNow) }
                        },
                        topBand = optin?.takeIf { selectedTab == MainTab.COURSE && !offline }?.band(),
                        // The shared shell's ending is coloured up to the clock, like a lesson's.
                        underStatusBar = practiceImmersive && practiceState.isFinished && cardShell,
                    ) { tab, contentModifier ->
                        when (tab) {
                            MainTab.COURSE -> {
                                val expiryCandidate = courseState.snapshot?.proExpiryNotice?.takeIf {
                                    BuildConfig.EXTERNAL_CHECKOUT_ENABLED && !offline && !accessActive &&
                                        !courseState.isLoading && !courseState.isRefreshing && !courseState.isStale &&
                                        courseState.error == null && !courseState.isSwitchingTrack &&
                                        !profileState.isLoading && adRequest == null && !limitOverlayVisible &&
                                        !widgetSetupOpen && !widgetPlacedNotice && !studySetupState.visible &&
                                        !languagePickerOpen && !goalPickerOpen && !checkoutVisible &&
                                        nextPartSheet == null && pendingNextPart == null && skipTestLesson == null &&
                                        feedbackState.prompt == null && !bugReportOpen && !bugReportIntroVisible &&
                                        !hsk30PaymentRejectionVisible && !hsk30PromoMustPrecedeWidget
                                }
                                LaunchedEffect(expiryCandidate) {
                                    if (expiryCandidate == null) {
                                        expirySheetToken = null
                                    } else if (expirySheetToken != expiryCandidate) {
                                        expirySheetToken = null
                                        val claimed = try { app.appSettings.claimProExpiryNotice(expiryCandidate) }
                                        catch (_: java.io.IOException) { false }
                                        if (claimed) expirySheetToken = expiryCandidate
                                    }
                                }
                                val expiryNoticeVisible = expiryCandidate != null && expirySheetToken == expiryCandidate
                                // ALR-30: the key of the recap the course map badge asked to reopen.
                                var recapRequest by remember { mutableStateOf<String?>(null) }
                                CourseScreen(
                                    state = courseState,
                                    limit = limitGate,
                                    hints = hints,
                                    onDismissHint = hintsViewModel::dismiss,
                                    onLesson = { lesson -> launchLesson(lesson) },
                                    onLockedLesson = { lesson ->
                                        if (offline) lessonNeedsInternet() else skipTestLesson = lesson
                                    },
                                    onTodayTask = ::openTodayTask,
                                    onOpenChest = courseViewModel::openRewardChest,
                                    onChestRewardConsumed = courseViewModel::consumeChestReward,
                                    onUnlockAnimationConsumed = courseViewModel::consumeLessonUnlock,
                                    onSwitchTrack = courseViewModel::switchCourseTrack,
                                    onHsk30PromoShown = courseViewModel::markHsk30PromoShown,
                                    onDismissHsk30Promo = courseViewModel::dismissHsk30Promo,
                                    hsk30PromoAllowed = adRequest == null && !limitOverlayVisible &&
                                        !widgetSetupOpen && !widgetPlacedNotice && !studySetupState.visible &&
                                        !languagePickerOpen && !goalPickerOpen && !checkoutVisible &&
                                        nextPartSheet == null && expirySheetToken == null,
                                    expiryNoticeVisible = expiryNoticeVisible,
                                    onUnlockHsk30 = ::openHsk30ContentGate,
                                    onOpenRecap = { key -> recapRequest = key },
                                    onOpenQuests = { questsOpen = true },
                                    questsSeen = courseViewModel.questsSeen,
                                    onOpenQuestChest = courseViewModel::openQuestChest,
                                    onOpenStreak = { streakOpen = true },
                                    onStreakStudy = ::studyFromStreak,
                                    onRetry = courseViewModel::load,
                                    onOpenPractice = { openPracticeTab() },
                                    modifier = contentModifier,
                                )
                                if (expiryNoticeVisible) {
                                    com.pomp.hskai.feature.course.ProExpirySheet(
                                        title = courseState.snapshot?.proExpiryTitle,
                                        onRestore = {
                                            expirySheetToken = null
                                            checkoutOrigin = "course_expired"
                                            checkoutVisible = true
                                        },
                                        onDismiss = { expirySheetToken = null },
                                    )
                                }
                                // ALR-15: a streak started elsewhere (the bot, voice,
                                // another device) is marked once on the course home,
                                // idle only — never over a sheet, a prompt or a loader, nor
                                // while a link is still opening its lesson over this screen.
                                var idleMomentClosed by remember { mutableStateOf<String?>(null) }
                                val momentIdle = requestedDestination == null &&
                                    !offline && !courseState.isLoading && !courseState.isRefreshing &&
                                    courseState.error == null && !courseState.hsk30PromoVisible &&
                                    courseState.questOpening == null && adRequest == null && !limitOverlayVisible &&
                                    !widgetSetupOpen && !widgetPlacedNotice && !studySetupState.visible &&
                                    !languagePickerOpen && !goalPickerOpen && !checkoutVisible &&
                                    nextPartSheet == null && pendingNextPart == null &&
                                    expirySheetToken == null && feedbackState.prompt == null &&
                                    optin?.openSheet == null
                                val homeMoment = courseState.map?.progress?.moment
                                val handledAtEntry = rememberHomeMomentHistory(homeMoment?.key, momentIdle)
                                val idleMoment = courseState.map?.progress?.let { progress ->
                                    StreakMoments.idle(
                                        moment = homeMoment,
                                        handled = handledAtEntry,
                                        weekStart = progress.weekStart,
                                        activityDates = progress.weekActivityDates,
                                        localDate = progress.localDate,
                                        keptDays = progress.streakFreezes?.days.orEmpty(),
                                        journey = progress.streakJourney,
                                    )
                                }?.takeIf { it.key != idleMomentClosed && momentIdle }
                                if (idleMoment != null) {
                                    // Full screen over the tabs, left only through its button.
                                    androidx.compose.ui.window.Dialog(
                                        onDismissRequest = {},
                                        properties = androidx.compose.ui.window.DialogProperties(
                                            dismissOnBackPress = false,
                                            dismissOnClickOutside = false,
                                            usePlatformDefaultWidth = false,
                                            decorFitsSystemWindows = false,
                                        ),
                                    ) {
                                        FullScreenDialogInsets()
                                        StreakMomentScreen(
                                            moment = idleMoment,
                                            onDone = { idleMomentClosed = idleMoment.key },
                                        )
                                    }
                                }
                                // ALR-35: a greeting on the day of the return, once, before its first lesson.
                                var returnClosed by remember { mutableStateOf<String?>(null) }
                                val returned = homeMoment?.takeIf {
                                    StreakMoments.validComeback(it, courseState.map?.progress?.streakJourney) &&
                                        it.key !in handledAtEntry && it.key != returnClosed && idleMoment == null && momentIdle
                                }
                                if (returned != null) {
                                    val done = {
                                        returnClosed = returned.key
                                        MomentLedger.mark(returned.key)
                                    }
                                    StreakReturnSheet(
                                        minutes = courseState.map?.progress?.streakJourney?.boost?.minutes ?: 10,
                                        onShown = { streakMomentEnvironment?.fire(returned.key, "shown") },
                                        onStudy = {
                                            streakMomentEnvironment?.fire(returned.key, "done")
                                            done()
                                            studyFromStreak()
                                        },
                                        onDismiss = {
                                            streakMomentEnvironment?.fire(returned.key, "close")
                                            done()
                                        },
                                    )
                                }
                                // ALR-19: the year in review, offered by the server on the
                                // course home inside its window, idle only, once; every number
                                // on its cards is the server's.
                                var yearClosed by remember { mutableStateOf<String?>(null) }
                                var yearReview by remember { mutableStateOf<YearReviewDto?>(null) }
                                // ALR-30: once by itself, or again from the course map badge.
                                val recapBadge = RecapPlan.badge(courseState.map?.progress?.recapBadge)
                                val yearKey = (YearReviewPlan.offered(homeMoment, handledAtEntry)?.takeIf { it != yearClosed }
                                    ?: recapBadge?.takeIf { it.kind == "year" && it.key == recapRequest }?.key)
                                    ?.takeIf { idleMoment == null && momentIdle }
                                LaunchedEffect(yearKey) {
                                    if (yearKey == null || yearReview?.key == yearKey) return@LaunchedEffect
                                    val loaded = (app.yearReviewRepository.load() as? ApiResult.Success)?.value
                                    if (loaded?.key == yearKey) yearReview = loaded else { yearClosed = yearKey; recapRequest = null }
                                }
                                val review = yearReview?.takeIf { it.key == yearKey }
                                if (review != null) {
                                    androidx.compose.ui.window.Dialog(
                                        onDismissRequest = {},
                                        properties = androidx.compose.ui.window.DialogProperties(
                                            dismissOnBackPress = false,
                                            dismissOnClickOutside = false,
                                            usePlatformDefaultWidth = false,
                                            decorFitsSystemWindows = false,
                                        ),
                                    ) {
                                        FullScreenDialogInsets()
                                        YearReviewScreen(
                                            review = review,
                                            report = { action, card ->
                                                app.applicationScope.launch {
                                                    app.studyPreferencesRepository.reportMoment(review.key, action, card = card)
                                                }
                                            },
                                            onDone = {
                                                yearClosed = review.key
                                                yearReview = null
                                                recapRequest = null
                                            },
                                        )
                                    }
                                }
                                // ALR-20: the week's or the month's recap, offered by the server
                                // with its facts on the course home, idle only, once, and never
                                // beside the year in review.
                                var recapClosed by remember { mutableStateOf<String?>(null) }
                                val recapOffer = (RecapPlan.offered(homeMoment, handledAtEntry)?.takeIf { it.key != recapClosed }
                                    ?: recapBadge?.takeIf { it.key == recapRequest && it.kind == "recap" })
                                    ?.takeIf { idleMoment == null && yearKey == null && momentIdle }
                                if (recapOffer != null) {
                                    androidx.compose.ui.window.Dialog(
                                        onDismissRequest = {},
                                        properties = androidx.compose.ui.window.DialogProperties(
                                            dismissOnBackPress = false,
                                            dismissOnClickOutside = false,
                                            usePlatformDefaultWidth = false,
                                            decorFitsSystemWindows = false,
                                        ),
                                    ) {
                                        FullScreenDialogInsets()
                                        RecapScreen(
                                            moment = recapOffer,
                                            report = { action, card ->
                                                app.applicationScope.launch {
                                                    app.studyPreferencesRepository.reportMoment(recapOffer.key, action, card = card)
                                                }
                                            },
                                            onDone = {
                                                recapClosed = recapOffer.key
                                                recapRequest = null
                                            },
                                        )
                                    }
                                }
                                // ALR-05: the Pro repair the server offers within 48 hours of a
                                // break, idle only and after any moment, once per offer.
                                var repairClosed by remember { mutableStateOf<String?>(null) }
                                val repairOffer = courseState.map?.progress?.streakRepair
                                    ?.takeIf {
                                        StreakMoments.validRepair(it) && it.until != repairClosed &&
                                            idleMoment == null && yearKey == null && recapOffer == null && momentIdle
                                    }
                                if (repairOffer != null) {
                                    StreakRepairDialog(
                                        offer = repairOffer,
                                        onRepair = { app.studyPreferencesRepository.repairStreak() },
                                        onDone = { repaired ->
                                            repairClosed = repairOffer.until
                                            if (repaired) courseViewModel.load()
                                        },
                                    )
                                }
                                // ALR-22: the widget scene opened today, once, idle only and after
                                // every other moment; a lesson's end has usually shown it already.
                                var lookClosed by remember { mutableStateOf<String?>(null) }
                                val looks = courseState.map?.progress?.widgetLooks
                                val looksHandledAtEntry = rememberHomeMomentHistory(looks?.momentKey, momentIdle)
                                val lookNow = looks
                                    ?.takeIf {
                                        WidgetScenes.new(it) != null && it.momentKey != lookClosed &&
                                            it.momentKey.orEmpty() !in looksHandledAtEntry &&
                                            idleMoment == null && yearKey == null && recapOffer == null &&
                                            repairOffer == null && momentIdle
                                    }
                                // Once it is on the screen it stays until the learner leaves it: the course is
                                // read again on the way back from the launcher's own window.
                                val openLook = remember(widgetSession.epoch) { HeldLooks() }
                                val lookOffer = openLook.of(lookNow, closed = lookClosed)
                                val lookKey = lookOffer?.momentKey
                                if (lookOffer != null && lookKey != null) {
                                    val heldLook = remember(lookKey) { HeldLook() }
                                    val lookAdds = heldLook.of(optin?.look?.takeIf { WidgetPin.fits(context) })
                                    androidx.compose.ui.window.Dialog(
                                        onDismissRequest = {},
                                        properties = androidx.compose.ui.window.DialogProperties(
                                            dismissOnBackPress = false,
                                            dismissOnClickOutside = false,
                                            usePlatformDefaultWidth = false,
                                            decorFitsSystemWindows = false,
                                        ),
                                    ) {
                                        FullScreenDialogInsets()
                                        NewScene(
                                            looks = lookOffer,
                                            days = courseState.map?.progress?.streak ?: 0,
                                            offer = lookAdds,
                                            optin = optin,
                                            report = { action ->
                                                if (action == "shown") MomentLedger.mark(lookKey)
                                                app.applicationScope.launch {
                                                    app.studyPreferencesRepository.reportMoment(lookKey, action)
                                                }
                                            },
                                            onDone = { lookClosed = lookKey },
                                        )
                                    }
                                }
                                // The reminder asks of the course home, after every other moment.
                                if (optin != null) CourseHomeAsks(
                                    optin,
                                    quiet = momentIdle && idleMoment == null && yearKey == null && recapOffer == null &&
                                        repairOffer == null && lookOffer == null && !bugReportOpen && !bugReportIntroVisible,
                                )
                                // One sheet at a time: onboarding/study prompts
                                // first, then the next part waits on the map.
                                nextPartSheet?.let { offer ->
                                    val next = offer.next
                                    if (next != null && adRequest == null && !limitOverlayVisible &&
                                        !widgetSetupOpen && !widgetPlacedNotice && !studySetupState.visible &&
                                        !languagePickerOpen && !goalPickerOpen && !checkoutVisible
                                    ) {
                                        com.pomp.hskai.feature.course.NextPartSheet(
                                            lesson = next,
                                            onContinue = {
                                                nextPartSheet = null
                                                launchLesson(next)
                                            },
                                            onDismiss = {
                                                nextPartSheet = null
                                                activityFeedback.prepare("lesson", offer.level, offer.finishedOrder)
                                            },
                                        )
                                    }
                                }
                            }

                            MainTab.PRACTICE -> CompositionLocalProvider(LocalCardShell provides cardShell) { PracticeScreen(
                                state = practiceState,
                                level = currentLevel,
                                language = currentLanguage,
                                limit = limitGate,
                                hints = hints,
                                onDismissHint = hintsViewModel::dismiss,
                                onDismissLimit = practiceViewModel::dismissLimit,
                                onOpenDictionary = {
                                    phrasebookOpen = false
                                    if (!dictionaryOpen) practiceOpened(PracticeSection.DICTIONARY)
                                    dictionaryOpen = true
                                },
                                onOpenReadyPhrases = {
                                    dictionaryOpen = false
                                    if (!phrasebookOpen) practiceOpened(PracticeSection.PHRASES)
                                    phrasebookOpen = true
                                },
                                onStartPractice = { tool, level, language ->
                                    if (hsk30ContentLocked()) openHsk30ContentGate()
                                    else practiceViewModel.startPractice(tool, level, language)
                                },
                                onSelectPracticeOption = practiceViewModel::selectPracticeOption,
                                onAdvancePractice = practiceViewModel::advancePractice,
                                onResetPractice = practiceViewModel::resetPractice,
                                onStartMistakeReview = {
                                    if (hsk30ContentLocked()) openHsk30ContentGate()
                                    else practiceViewModel.startMistakeReview()
                                },
                                onAnswerReview = practiceViewModel::answerReview,
                                onAnswerReviewTokens = practiceViewModel::answerReviewTokens,
                                onSelectMistakeCategory = practiceViewModel::selectMistakeCategory,
                                onAdvanceReview = practiceViewModel::advanceReview,
                                onResetReview = practiceViewModel::resetReview,
                                onSpeakReview = practiceViewModel::playReviewAudio,
                                onStartExam = { examLevel ->
                                    if (hsk30ContentLocked()) openHsk30ContentGate()
                                    else practiceViewModel.startExam(examLevel, currentLanguage)
                                },
                                onSelectExamOption = practiceViewModel::selectExamOption,
                                onAdvanceExam = practiceViewModel::advanceExam,
                                onResetExam = practiceViewModel::resetExam,
                                onOpenDrill = ::launchDrill,
                                onSectionOpened = { practiceOpened(it) },
                                request = practiceRequest,
                                onRequestConsumed = { practiceRequest = null },
                                offline = offline,
                                hsk30Locked = hsk30ContentLocked(),
                                onUnlockHsk30 = ::openHsk30ContentGate,
                                modifier = contentModifier,
                            ) }

                            MainTab.VOICE -> if (offline) OfflineRequired(contentModifier) else VoiceScreen(
                                state = voiceState,
                                level = currentLevel,
                                language = currentLanguage,
                                limit = limitGate,
                                hints = hints,
                                onDismissHint = hintsViewModel::dismiss,
                                onSelectRole = voiceViewModel::selectRole,
                                onOpenVoice = {
                                    if (voiceV8Topic == null) practiceOpened(PracticeSection.VOICE, PracticeEntry.TAB)
                                    voiceV8Topic = VoiceV8Topic.forRole(voiceState.selectedRole).id
                                },
                                onEndSession = voiceViewModel::endSession,
                                onReset = voiceViewModel::reset,
                                onRetryStatus = voiceViewModel::loadStatus,
                                modifier = contentModifier,
                            )

                            MainTab.RATING -> if (offline) {
                                OfflineRequired(contentModifier)
                            } else if (hasFriends && ratingState.tab == RatingTab.FRIENDS) {
                                FriendsScreen(
                                    state = friendsState,
                                    actions = friendsViewModel,
                                    invited = ratingState.referral?.items.orEmpty(),
                                    onOpenUser = { user ->
                                        ratingViewModel.clearChallengeFeedback()
                                        ratingUserOpen = user
                                    },
                                    onOpenRating = { ratingViewModel.selectTab(RatingTab.LEAGUE) },
                                    onBack = { ratingViewModel.selectTab(RatingTab.LEAGUE) }
                                        .takeIf { ratingState.friendsFromLeague },
                                    modifier = contentModifier,
                                )
                            } else RatingScreen(
                                state = ratingState,
                                hints = hints,
                                onDismissHint = hintsViewModel::dismiss,
                                onSelectTab = ratingViewModel::selectTab,
                                onOpenUser = { user ->
                                    ratingViewModel.clearChallengeFeedback()
                                    ratingUserOpen = user
                                },
                                onInviteFriends = { link -> shareText(context, link) },
                                onChallenge = { ref ->
                                    ratingViewModel.challenge(ref, currentLevel, currentLanguage)
                                },
                                onRetry = ratingViewModel::load,
                                modifier = contentModifier,
                                onOpenFriends = ratingViewModel::openFriendsFromLeague.takeIf { hasFriends },
                                friendRequests = friendsState.requestCount,
                            )

                            MainTab.PROFILE -> if (offline) OfflineRequired(contentModifier) else ProfileScreen(
                                account = state.account,
                                state = profileState,
                                settings = settingsState,
                                hints = hints,
                                onDismissHint = hintsViewModel::dismiss,
                                courseProgress = courseState.map?.progress,
                                courseUser = courseState.map?.user,
                                onOpenMistakes = {
                                    practiceRequest = PracticeRequest.MISTAKES
                                    openPracticeTab(PracticeEntry.PROFILE)
                                },
                                onOpenStreak = { streakOpen = true }.takeIf { courseState.map?.progress?.streakJourney != null },
                                onOpenFriends = {
                                    ratingViewModel.selectTab(RatingTab.FRIENDS)
                                    selectedTab = MainTab.RATING
                                },
                                dailyXp = courseState.map?.progress?.dailyXp ?: 0,
                                dailyGoal = dailyGoal,
                                notificationsEnabled = notificationsOn && phoneShowsReminders,
                                onOpenGoal = { goalPickerOpen = true },
                                onOpenLanguage = { languagePickerOpen = true },
                                onToggleNotifications = toggleLocalReminder,
                                onOpenWidget = {
                                    widgetPromptFromOnboarding = false
                                    scope.launch {
                                        app.widgetStore.markInstallPromptShown(LocalDate.now().toString())
                                    }
                                    widgetSetupOpen = true
                                },
                                onOpenSupport = openSignedInExternal,
                                websiteOpening = websiteOpening,
                                onReportProblem = openBugReport,
                                reportVisible = bugReportOpen || bugReportIntroVisible,
                                onSettingsVisibilityChange = { profileSettingsOpen = it },
                                onOpenNotifications = {
                                    inboxViewModel.load()
                                    inboxOpen = true
                                },
                                onRefresh = {
                                    profileViewModel.load()
                                    profileViewModel.loadWords(force = true)
                                    courseViewModel.load()
                                    if (identitiesState.busyProvider == null) identitiesViewModel.refresh()
                                },
                                onLoadWords = profileViewModel::loadWords,
                                onOpenWordReview = { launchDrill(DrillMode.RECOGNITION) },
                                onSelectLanguage = settingsViewModel::setLanguage,
                                onSelectGoal = { value ->
                                    scope.launch { app.appSettings.setDailyGoal(value) }
                                    studySetupViewModel.chooseDailyGoalXp(value)
                                },
                                onLogout = { signOut(false) },
                                onUnlinkDevice = { signOut(true) },
                                courseTrack = courseState.map?.hsk30?.activeTrack
                                    ?: if (currentLevel.startsWith("nhsk")) "hsk30" else "hsk20",
                                hsk30Enabled = courseState.map?.hsk30?.access?.featureEnabled == true,
                                hsk30IsNew = courseState.map?.hsk30?.newBadge?.isNew == true,
                                friendRequests = if (hasFriends) friendsState.requestCount else 0,
                                friendsOpen = hasFriends,
                                hsk30LiveLevels = courseState.map?.hsk30?.liveLevels.orEmpty(),
                                hsk30 = courseState.map?.hsk30,
                                onOpenApps = {
                                    openExternal(
                                        context,
                                        BuildConfig.API_ORIGIN.trimEnd('/') + "/desktop-" + "down" + "load?lang=" + currentLanguage,
                                    )
                                },
                                onOpenCourse = { selectedTab = MainTab.COURSE },
                                onUnlockHsk30 = ::openHsk30ContentGate,
                                onStartTrial = profileViewModel::startTrial,
                                onSwitchCourseTrack = courseViewModel::switchCourseTrack,
                                modifier = contentModifier,
                                identities = identitiesState,
                                onLoadIdentities = identitiesViewModel::refresh,
                                onConnectIdentity = identitiesViewModel::connect,
                                onDisconnectIdentity = identitiesViewModel::disconnect,
                                onIdentitiesBrowserOpened = identitiesViewModel::browserUrlOpened,
                                onIdentityExternalLaunchFailed = identitiesViewModel::externalLaunchFailed,
                                onCancelIdentityConnection = identitiesViewModel::cancelConnection,
                                onReopenIdentityTelegram = identitiesViewModel::reopenTelegram,
                                onSaveProfile = profileViewModel::saveProfile,
                                profileSaving = profileState.profileSaving,
                                onOpenSubscription = { renewal ->
                                    checkoutOrigin = if (renewal) "profile_renewal" else "profile_subscription"
                                    checkoutVisible = true
                                },
                                subscriptionCheckoutAvailable = BuildConfig.FLAVOR == "direct",
                                accountDeletion = accountDeletionState,
                                onRequestAccountDeletion = accountDeletionViewModel::open,
                                onConfirmAccountDeletion = accountDeletionViewModel::confirm,
                                onDismissAccountDeletion = accountDeletionViewModel::dismiss,
                            )
                        }
                    }

                    if (voiceV8Open) {
                        VoiceV8Screen(
                            state = voiceState,
                            topicId = voiceV8Topic ?: VoiceV8Topic.FREE.id,
                            onTopicSelected = { voiceV8Topic = it },
                            prefs = VoiceV8Prefs(
                                pinyin = voiceV8Pinyin,
                                translation = voiceV8Translation,
                                backdrop = voiceV8Backdrop,
                            ),
                            onPrefsChange = { next ->
                                scope.launch {
                                    app.appSettings.setVoiceV8Pinyin(next.pinyin)
                                    app.appSettings.setVoiceV8Translation(next.translation)
                                    app.appSettings.setVoiceV8Backdrop(next.backdrop)
                                }
                            },
                            limit = limitGate,
                            actions = VoiceV8Actions(
                                startFromMicrophone = { live ->
                                    voiceViewModel.startFromMicrophone(currentLevel, currentLanguage, live)
                                },
                                startWithText = { text ->
                                    voiceViewModel.startWithText(currentLevel, currentLanguage, text)
                                },
                                toggleRecording = voiceViewModel::toggleRecording,
                                sendText = voiceViewModel::sendTypedMessage,
                                endSession = voiceViewModel::endSession,
                                changeTopic = voiceViewModel::changeTopic,
                                selectRole = voiceViewModel::selectRole,
                                cancelRecording = voiceViewModel::cancelRecording,
                                restart = voiceViewModel::reset,
                                exit = {
                                    voiceViewModel.exitConversation()
                                    voiceV8Topic = null
                                },
                            ),
                        )
                    }

                    if (widgetSetupOpen) {
                        val finishWidgetPrompt: (placed: Boolean) -> Unit = { placed ->
                            WidgetScheduler.schedule(context)
                            widgetSetupOpen = false
                            if (widgetPromptFromOnboarding) {
                                widgetPromptFromOnboarding = false
                                widgetOfferHandled = true
                            }
                            // The prompt closes at once; the confirmation takes its place.
                            if (placed) widgetPlacedNotice = true
                        }
                        // Decided when it opens: a widget that lands meanwhile ends the
                        // offer, it does not turn into the other screen.
                        val offered = remember { optin?.takeIf { it.open && !WidgetScheduler.hasWidgets(context) } }
                        if (offered != null) SettingsWidgetOffer(
                            offered,
                            onLeave = { widgetSetupOpen = false },
                            onPlaced = { finishWidgetPrompt(true) },
                        ) else WidgetInstallPromptScreen(
                            onDismiss = {
                                widgetSetupOpen = false
                                if (widgetPromptFromOnboarding) {
                                    widgetPromptFromOnboarding = false
                                    widgetOfferHandled = true
                                }
                            },
                            onInstalled = { finishWidgetPrompt(false) },
                            onPlaced = { finishWidgetPrompt(true) },
                        )
                    } else if (studySetupState.visible && studySetupMayShow(pendingNextPart != null, courseState.chestOnScreen)) {
                        StudySetupSheet(
                            language = currentLanguage,
                            state = studySetupState,
                            onDismiss = studySetupViewModel::dismiss,
                            onGoal = studySetupViewModel::chooseGoal,
                            onTime = studySetupViewModel::chooseTime,
                            onFocus = studySetupViewModel::chooseFocus,
                        )
                    } else {
                        if (languagePickerOpen) {
                            LanguagePicker(
                                current = state.account.language,
                                onPick = { language ->
                                    languagePickerOpen = false
                                    settingsViewModel.setLanguage(language)
                                },
                                onDismiss = { languagePickerOpen = false },
                            )
                        }

                        if (goalPickerOpen) {
                            DailyGoalPicker(
                                current = dailyGoal,
                                onPick = { value ->
                                    goalPickerOpen = false
                                    // Written locally at once so the profile does
                                    // not lag behind the tap, and sent on, because
                                    // the Mini App reads the same number.
                                    scope.launch { app.appSettings.setDailyGoal(value) }
                                    studySetupViewModel.chooseDailyGoalXp(value)
                                },
                                onDismiss = { goalPickerOpen = false },
                            )
                        }
                    }

                    if (widgetPlacedNotice) {
                        WidgetPlacedNotice(onDone = { widgetPlacedNotice = false })
                    }

                    val ad = adRequest
                    if (ad != null) {
                        val adViewModel: AdViewModel = viewModel(
                            key = "ad-${ad.requestId}",
                            viewModelStoreOwner = sessionOwner,
                            factory = AdViewModel.Factory(
                                repository = app.featureRepository,
                                placement = ad.placement,
                                lessonOrder = ad.lessonOrder,
                            ),
                        )
                        val adState by adViewModel.state.collectAsStateWithLifecycle()
                        // The learner keeps seeing the current app screen while
                        // media loads. The card appears only when the ad is
                        // real, which avoids the full-screen grey reopening
                        // effect seen in the emulator capture.
                        LaunchedEffect(adState.finished, adState.unavailable) {
                            if (adState.finished || adState.unavailable) adRequest = null
                        }
                        AdScreen(
                            state = adState,
                            onContinue = adViewModel::onContinue,
                            onClose = { adRequest = null },
                            onOpenLink = openSignedInExternal,
                        )
                    }
                } }
            }

            // Also while the flag is still loading: a scanned code may be answered first.
            FriendsSheets(
                state = friendsState,
                actions = friendsViewModel,
                referral = ratingState.referral,
                onShare = { text -> shareText(context, text) },
                myAvatarKey = profileState.profile?.user?.avatarKey.orEmpty(),
            )

            if (courseState.isSwitchingTrack) {
                LessonEntryOverlay(
                    alpha = 1f,
                    key = courseState.map?.level ?: "course-track-switch",
                    titleRes = R.string.course_track_switch_title,
                    subtitleRes = R.string.course_track_switch_subtitle,
                )
            }

            courseState.trackError?.let { error ->
                HskCenteredModal(
                    onDismissRequest = courseViewModel::consumeTrackError,
                    title = stringResource(R.string.hsk_course_course_picker_version),
                    subtitle = stringResource(error.messageRes),
                    icon = Icons.Filled.WarningAmber,
                    tone = HskModalTone.WARNING,
                    centeredHeader = true,
                    onCloseClick = courseViewModel::consumeTrackError,
                    closeContentDescription = stringResource(R.string.hsk_common_action_close),
                    footer = {
                        HskModalPrimaryButton(
                            text = stringResource(R.string.hsk_course_lesson_flow_retry),
                            onClick = courseViewModel::retryTrackSwitch,
                        )
                    },
                )
            }

            if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED && hsk30PaymentRejectionVisible) {
                val dismissRejected: () -> Unit = {
                    hsk30PaymentRejectionVisible = false
                    openLesson = null
                    selectedTab = MainTab.COURSE
                    courseViewModel.switchCourseTrack("hsk20")
                }
                HskCenteredModal(
                    onDismissRequest = dismissRejected,
                    title = stringResource(R.string.hsk30_payment_rejected_title),
                    subtitle = stringResource(R.string.hsk30_payment_rejected_body),
                    icon = Icons.Filled.WarningAmber,
                    tone = HskModalTone.WARNING,
                    centeredHeader = true,
                    dismissOnBackPress = false,
                    dismissOnClickOutside = false,
                    onCloseClick = dismissRejected,
                    closeContentDescription = stringResource(R.string.hsk30_access_back_hsk20),
                    footer = {
                        HskModalPrimaryButton(
                            text = stringResource(R.string.hsk30_payment_retry),
                            onClick = {
                                hsk30PaymentRejectionVisible = false
                                openLesson = null
                                selectedTab = MainTab.COURSE
                                openHsk30ContentGate()
                            },
                        )
                    },
                )
            }
            if (bugReportIntroVisible) {
                BugReportIntroSheet(
                    loading = bugReportCapturing,
                    shakeEnabled = shakeToReportEnabled,
                    onShakeChanged = { enabled ->
                        scope.launch { app.appSettings.setShakeToReport(enabled) }
                    },
                    onContinue = {
                        if (!bugReportCapturing) {
                            bugReportIntroVisible = false
                            bugReportOpen = true
                        }
                    },
                    onDismiss = {
                        introCaptureGeneration += 1
                        bugReportIntroVisible = false
                        bugReportScreenshot = null
                        bugReportCapturing = false
                    },
                )
            }
            if (bugReportOpen) {
                BugReportDialog(
                    repository = app.featureRepository,
                    screenshot = bugReportScreenshot,
                    screen = bugReportSource,
                    onDismiss = {
                        bugReportOpen = false
                        bugReportScreenshot = null
                    },
                )
            }
        }
    }
}

@Composable
private fun LessonHost(
    app: HskAiApplication,
    viewModelStoreOwner: ViewModelStoreOwner,
    launch: LessonLaunch,
    level: String,
    language: com.pomp.hskai.core.i18n.AppLanguage,
    pinyin: PinyinVisibility,
    /** Read once per attempt, for the run of correct answers this lesson continues. */
    map: com.pomp.hskai.domain.model.CourseMap?,
    limit: LimitGate,
    accessChanged: Boolean,
    showTodayPlanHint: Boolean,
    /**
     * [completed] says whether the lesson was actually finished and reported,
     * [firstStudy] whether it was the learner's very first finished lesson.
     */
    onExit: (completed: Boolean, firstStudy: Boolean) -> Unit,
) {
    val lesson = launch.lesson
    // As it was when the lesson began: the map may already be a newer one at its end.
    val way = remember(launch.attemptKey) { map?.let { LessonWay.of(it.units, lesson) } }
    val resumeStore = remember(app, viewModelStoreOwner) { app.appSettings.sessionLessonResumeStore() }
    val model: LessonViewModel = viewModel(
        key = "lesson-$level-${lesson.order}",
        viewModelStoreOwner = viewModelStoreOwner,
        factory = LessonViewModel.Factory(
            repository = app.courseRepository,
            audioPlayer = app.lessonAudioPlayer,
            level = level,
            lessonOrder = lesson.order,
            language = language,
            resumeStore = resumeStore,
            // Only the rank-up board uses it, and only when the lesson moved
            // the learner up the weekly league.
            featureRepository = app.featureRepository,
            voiceRecorder = app.voiceRecorder,
            adaptiveRepository = app.adaptiveLessonRepository,
            learningLoopRepository = app.learningLoopRepository,
        ),
    )
    val lessonState by model.state.collectAsStateWithLifecycle()
    LearningLoopLeaseGuard(onInterrupt = model::interruptLearningLoop)
    LaunchedEffect(lessonState.outcome) {
        if (lessonState.outcome is LessonOutcome.Completed) app.widgetCoordinator.refresh()
    }
    val scope = rememberCoroutineScope()
    var pinyinSheetOpen by remember { mutableStateOf(false) }
    val halfCard by app.appSettings.lessonHalfCard.collectAsStateWithLifecycle(initialValue = true)

    LaunchedEffect(launch.attemptKey) {
        model.beginAttempt(
            launch.attemptKey,
            RhythmStart.of(
                map, lesson, LocalDate.now(),
                half = app.appSettings.lessonHalfCard.first(),
                noPinyinKeyboard = app.appSettings.hasNoPinyinKeyboard(),
            ),
        )
    }
    LaunchedEffect(accessChanged, launch.attemptKey) {
        if (accessChanged) model.load()
    }
    DisposableEffect(model, launch.attemptKey) {
        onDispose { model.endAttempt(launch.attemptKey) }
    }

    // Registered for its context only: the floating AI button stays off the
    // lesson and its celebration, and the chat is reached from the questions
    // the lesson offers after a wrong answer.
    com.pomp.hskai.feature.assistant.AssistantScreen(
        com.pomp.hskai.feature.assistant.lessonAssistantContext(lessonState, launch.attemptKey),
        bottomBar = false,
        priority = 10,
        showButton = false,
    )
    // After a wrong answer the lesson offers questions for the AI chat; they
    // exist only while the chat itself is switched on.
    val assistant = com.pomp.hskai.feature.assistant.LocalAssistant.current
    val assistantEnabled = assistant?.controller?.state?.collectAsStateWithLifecycle()?.value?.enabled == true

    LessonScreen(
        state = lessonState,
        limit = limit,
        pinyin = pinyin,
        showTodayPlanHint = showTodayPlanHint,
        way = way,
        onAnswerChoice = model::answerChoice,
        onAnswerBuilder = model::answerBuilder,
        onAnswerPairs = model::answerMatchPairs,
        onAcknowledge = model::acknowledge,
        onAdvance = model::advance,
        onPlayAudio = model::playAudio,
        onSpeakPronunciation = model::speakPronunciation,
        onSkipPronunciation = model::skipPronunciation,
        onSpeakPicture = model::speakPicture,
        onSkipPicture = model::skipPicture,
        onContinuePicture = model::continuePicture,
        onRetryCompletion = model::retryCompletion,
        onOpenPinyinSettings = { pinyinSheetOpen = true },
        onOpenWriter = model::openWriter,
        onShowWriterCharacter = model::showWriterCharacter,
        onCloseWriter = model::closeWriter,
        onAnswerAdaptive = model::answerAdaptive,
        onContinueAdaptive = model::continueAdaptive,
        onAnswerLearningLoop = model::answerLearningLoop,
        onContinueLearningLoop = model::continueLearningLoop,
        onSkipListening = model::skipListening,
        onContinueHalf = model::continueHalf,
        onReload = model::load,
        onDrawStroke = model::drawStroke,
        onSkipWriting = model::skipWriting,
        onContinueWriting = model::continueWriting,
        onNoPinyinKeyboard = {
            model.skipTyping()
            scope.launch { app.appSettings.setNoPinyinKeyboard() }
        },
        onContinueTyping = model::continueTyping,
        onAnswerBlocks = model::answerBlocks,
        onPlaySlowAudio = { model.playAudio(it, slow = true) },
        onSpeakLearningLoop = model::speakLearningLoopLine,
        settingsSheet = { guardedExit ->
            if (pinyinSheetOpen) {
                PinyinPicker(
                    current = pinyin,
                    onPick = { value ->
                        scope.launch { app.appSettings.setPinyinVisibility(value) }
                        pinyinSheetOpen = false
                    },
                    onDismiss = { pinyinSheetOpen = false },
                    onExit = { pinyinSheetOpen = false; guardedExit() },
                    halfCard = halfCard.takeIf { lessonState.rhythm != null },
                    onHalfCard = { value ->
                        model.setHalfCard(value)
                        scope.launch { app.appSettings.setLessonHalfCard(value) }
                    },
                )
            }
        },
        onExit = {
            val finished = lessonState.outcome as? LessonOutcome.Completed
            model.endAttempt(launch.attemptKey)
            onExit(finished != null, finished != null && StreakMoments.isFirstStudy(finished.gamification))
        },
        onAskAssistant = if (assistant != null && assistantEnabled) assistant.ask else null,
    )

}

/**
 * Mini App `App.pinyinSheet()`. The setting already existed here but had no
 * control anywhere in the app, so a learner could not turn pinyin off the way
 * the Mini App lets them.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun PinyinPicker(
    current: PinyinVisibility,
    onPick: (PinyinVisibility) -> Unit,
    onDismiss: () -> Unit,
    onExit: (() -> Unit)? = null,
    /** The Panda card in the middle of the lesson; null hides the switch. */
    halfCard: Boolean? = null,
    onHalfCard: (Boolean) -> Unit = {},
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = onExit != null)
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = PompColors.PaperRaised,
    ) {
        Column(Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small)) {
            Text(
                text = stringResource(if (onExit != null) R.string.hsk_course_lesson_settings_title else R.string.hsk_course_pinyin_settings_h),
                style = androidx.compose.material3.MaterialTheme.typography.titleMedium,
                color = PompColors.Ink,
            )
            androidx.compose.foundation.layout.Spacer(Modifier.padding(PompSpacing.XSmall))
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState())) {
                if (onExit != null) {
                    Text(
                        text = stringResource(R.string.hsk_course_pinyin_settings_h),
                        style = androidx.compose.material3.MaterialTheme.typography.labelLarge,
                        color = PompColors.InkSecondary,
                        modifier = Modifier.padding(vertical = PompSpacing.Small),
                    )
                }
                PinyinVisibility.entries.forEach { option ->
                    val selected = option == current
                    val labelRes = when (option) {
                        PinyinVisibility.ALL -> R.string.lesson_pinyin_all
                        PinyinVisibility.NEW_WORDS_ONLY -> R.string.lesson_pinyin_new
                        PinyinVisibility.OFF -> R.string.hsk_course_pinyin_settings_off
                    }
                    Surface(
                        color = if (selected) PompColors.CinnabarSoft else PompColors.PaperRaised,
                        shape = androidx.compose.foundation.shape.RoundedCornerShape(14.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                            .padding(vertical = PompSpacing.XSmall)
                            .semantics { this.selected = selected },
                        onClick = { onPick(option) },
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
                            modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
                        ) {
                        androidx.compose.material3.RadioButton(
                            selected = selected,
                            onClick = null,
                            colors = androidx.compose.material3.RadioButtonDefaults.colors(
                                selectedColor = PompColors.Cinnabar,
                                unselectedColor = PompColors.InkSecondary,
                            ),
                        )
                        Text(
                            text = stringResource(labelRes),
                            style = androidx.compose.material3.MaterialTheme.typography.bodyLarge,
                            color = if (selected) PompColors.CinnabarInk else PompColors.Ink,
                            modifier = Modifier.weight(1f),
                        )
                        }
                    }
                }
            }
            if (halfCard != null) RhythmHalfSwitch(halfCard, onHalfCard)
            if (onExit != null) {
                androidx.compose.material3.HorizontalDivider(Modifier.padding(top = PompSpacing.Small), color = PompColors.Divider)
                androidx.compose.material3.TextButton(
                    onClick = onExit,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                ) {
                    Text(stringResource(R.string.hsk_course_lesson_settings_exit), color = PompColors.InkSecondary)
                }
            }
            androidx.compose.foundation.layout.Spacer(Modifier.padding(12.dp))
        }
    }
}


private fun openExternal(context: android.content.Context, url: String): Boolean {
    if (url.isBlank()) return false
    return try {
        context.startActivity(
            Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
        )
        true
    } catch (_: ActivityNotFoundException) {
        false
    }
}

private fun shareText(context: Context, text: String): Boolean {
    if (text.isBlank()) return false
    return runCatching {
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, text)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(Intent.createChooser(send, null).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        })
        true
    }.getOrDefault(false)
}

private fun String.lstripAt(): String = removePrefix("@")

private const val SCREEN_CENTER_AD_DELAY_MS = 700L

/**
 * One ad to show, in one of the two places the product has left: after a
 * lesson, or in the centre of the screen.
 *
 * [requestId] only keys the ViewModel so that a second ad gets a fresh one.
 * It carries no meaning for the server — an ad opens nothing, so there is
 * nothing to bind it to.
 */
private data class AdRequest(
    val placement: String,
    val lessonOrder: Int = 0,
    val requestId: String = UUID.randomUUID().toString(),
)

private data class LessonLaunch(
    val lesson: CourseLesson,
    val attemptKey: String,
)

/** A completed part and, once the refreshed map confirms it, the next one. */
private data class NextPartOffer(
    val level: String,
    val finishedOrder: Int,
    val next: CourseLesson? = null,
    val chestAsked: Boolean = false,
)

internal data class DrillLaunch(
    val mode: DrillMode,
    val attemptKey: String = UUID.randomUUID().toString(),
) {
    /** Every opening owns a fresh ViewModel, even for the same drill mode. */
    val viewModelKey: String
        get() = "drill-$attemptKey"
}

@Composable
private fun rememberSessionViewModelStoreOwner(): SessionViewModelStoreOwner {
    val owner = remember { SessionViewModelStoreOwner() }
    DisposableEffect(owner) {
        onDispose(owner::clear)
    }
    return owner
}

/**
 * After the one-time 2,920ms Golden Logo finishes, leave its complete final
 * frame on screen until the authenticated content finishes loading. No second
 * startup animation or second audio/haptic event is allowed.
 */
@Composable
private fun LaunchWaitScreen() {
    Surface(color = PompColors.Paper, modifier = Modifier.fillMaxSize()) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            HskBrandLoader(launch = true, holdLaunchFrame = true)
        }
    }
}

@Composable
private fun SplashScreen(onLaunchAnimationFinished: (() -> Unit)? = null) {
    Surface(color = PompColors.Paper, modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            HskBrandLoader(
                launch = onLaunchAnimationFinished != null,
                onLaunchAnimationFinished = { onLaunchAnimationFinished?.invoke() },
            )
        }
    }
}

/** Shows the last local course map while a cold-start bearer refresh is offline. */
@Composable
private fun OfflineCourseEntry(
    app: HskAiApplication,
    onRetry: () -> Unit,
) {
    val courseState by produceState(
        initialValue = com.pomp.hskai.feature.course.CourseUiState(),
        key1 = app,
    ) {
        value = when (val result = app.courseRepository.courseMap()) {
            is com.pomp.hskai.core.network.ApiResult.Success ->
                com.pomp.hskai.feature.course.CourseUiState(
                    isLoading = false,
                    isRefreshing = false,
                    snapshot = result.value,
                    error = result.value.refreshError,
                )

            is com.pomp.hskai.core.network.ApiResult.Failure ->
                com.pomp.hskai.feature.course.CourseUiState(
                    isLoading = false,
                    isRefreshing = false,
                    error = result.error,
                )
        }
    }
    CourseScreen(
        state = courseState,
        limit = LimitGate(),
        onLesson = {},
        onTodayTask = {},
        onOpenChest = {},
        onChestRewardConsumed = {},
        onRetry = onRetry,
        modifier = Modifier.fillMaxSize(),
    )
}

@Composable
private fun BootstrapErrorScreen(errorRes: Int, onRetry: () -> Unit) {
    Surface(color = PompColors.Paper, modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                text = stringResource(errorRes),
                style = androidx.compose.material3.MaterialTheme.typography.bodyLarge,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
            androidx.compose.foundation.layout.Spacer(Modifier.padding(8.dp))
            OutlinedButton(onClick = onRetry) {
                Text(stringResource(R.string.hsk_course_lesson_flow_retry))
            }
        }
    }
}

private class LinkViewModelFactory(
    private val authRepository: AuthRepository,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T =
        LinkViewModel(authRepository) as T
}
