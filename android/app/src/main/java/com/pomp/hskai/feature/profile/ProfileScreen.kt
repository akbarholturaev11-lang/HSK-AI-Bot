package com.pomp.hskai.feature.profile

import android.app.Activity
import android.content.Intent
import android.content.Context
import android.net.Uri
import android.graphics.Bitmap
import android.view.View
import android.provider.Settings
import com.pomp.hskai.core.auth.authActivity
import androidx.compose.foundation.BorderStroke
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.HelpOutline
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.HelpOutline
import androidx.compose.material.icons.filled.Alarm
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.People
import androidx.compose.material.icons.filled.PersonOutline
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.TrackChanges
import androidx.compose.material.icons.filled.WarningAmber
import androidx.compose.material.icons.filled.Widgets
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalDestructiveButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.AuthProvider
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.auth.LinkedAccount
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.serverInstant
import com.pomp.hskai.feature.course.Hsk30LevelChoiceDialog
import com.pomp.hskai.core.settings.DEFAULT_SHAKE_TO_REPORT
import com.pomp.hskai.feature.feedback.captureReportScreen
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.core.design.components.HskNewLabel
import com.pomp.hskai.core.design.components.HskProCrownBadge
import com.pomp.hskai.core.design.components.HskSectionTitle
import com.pomp.hskai.core.navigation.LocalMainBottomInset
import com.pomp.hskai.feature.update.AppUpdateCard
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.navigation.PracticeTool
import com.pomp.hskai.core.settings.AppSettings
import com.pomp.hskai.core.settings.AppThemeMode
import com.pomp.hskai.data.api.AndroidHintDto
import com.pomp.hskai.data.api.StudyTimeDto
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.domain.model.CourseHsk30
import com.pomp.hskai.domain.model.CourseProgress
import com.pomp.hskai.domain.model.CourseUser
import com.pomp.hskai.feature.assistant.AssistantScreen
import com.pomp.hskai.feature.assistant.profileAssistantContext
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet as ModalBottomSheet
import com.pomp.hskai.feature.course.GoalRing
import com.pomp.hskai.feature.hint.SectionHint
import com.pomp.hskai.feature.rating.FriendRequestBadge
import com.pomp.hskai.feature.optin.LocalReminderOptin
import com.pomp.hskai.feature.optin.WidgetCard
import com.pomp.hskai.feature.optin.WidgetScenesPage
import com.pomp.hskai.feature.studytime.LocalStudyTimeGate
import com.pomp.hskai.feature.studytime.StudyTimeSheet
import com.pomp.hskai.feature.studytime.StudyTimes
import com.pomp.hskai.widget.WidgetScenes
import com.pomp.hskai.widget.WidgetScheduler
import kotlinx.coroutines.launch
import java.time.format.DateTimeFormatter
import java.util.Locale

/**
 * Android profile follows the Mini App profile surface. The Settings entry is
 * intentionally Android-specific because appearance and device controls live there.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProfileScreen(
    account: LinkedAccount,
    state: ProfileUiState,
    settings: ProfileSettingsState,
    hints: List<AndroidHintDto> = emptyList(),
    onDismissHint: (String) -> Unit = {},
    courseProgress: CourseProgress?,
    courseUser: CourseUser?,
    onOpenMistakes: (() -> Unit)? = null,
    onOpenFriends: () -> Unit,
    /** The streak window; null while the streak journey is closed. */
    onOpenStreak: (() -> Unit)? = null,
    dailyXp: Int,
    dailyGoal: Int,
    notificationsEnabled: Boolean,
    onOpenGoal: () -> Unit,
    onOpenLanguage: () -> Unit,
    onToggleNotifications: (Boolean) -> Unit,
    onOpenWidget: () -> Unit,
    onOpenSupport: (String) -> Unit,
    websiteOpening: Boolean = false,
    onReportProblem: (Bitmap?) -> Unit = {},
    reportVisible: Boolean = false,
    onSettingsVisibilityChange: (Boolean) -> Unit = {},
    onRefresh: () -> Unit,
    onLogout: () -> Unit,
    onUnlinkDevice: () -> Unit,
    courseTrack: String = "hsk20",
    hsk30Enabled: Boolean = false,
    hsk30IsNew: Boolean = false,
    /** Friend requests that wait for an answer; 0 while the learner has no course friends. */
    friendRequests: Int = 0,
    /** Course friends are open for this learner. */
    friendsOpen: Boolean = false,
    hsk30LiveLevels: List<String> = listOf("nhsk1"),
    hsk30: CourseHsk30? = null,
    onOpenApps: () -> Unit = {},
    onOpenCourse: () -> Unit = {},
    onUnlockHsk30: () -> Unit = {},
    onStartTrial: () -> Unit = {},
    onSwitchCourseTrack: (String, String?) -> Unit = { _, _ -> },
    modifier: Modifier = Modifier,
    identities: IdentitiesUiState = IdentitiesUiState(),
    onLoadIdentities: () -> Unit = {},
    onConnectIdentity: (AuthProvider, Activity?) -> Unit = { _, _ -> },
    onDisconnectIdentity: (String) -> Unit = {},
    onIdentitiesBrowserOpened: () -> Unit = {},
    onIdentityExternalLaunchFailed: (String) -> Unit = {},
    onCancelIdentityConnection: () -> Unit = {},
    onReopenIdentityTelegram: () -> Unit = {},
    onSaveProfile: (String, String) -> Unit = { _, _ -> },
    profileSaving: Boolean = false,
    onOpenSubscription: (renewal: Boolean) -> Unit = {},
    subscriptionCheckoutAvailable: Boolean = BuildConfig.FLAVOR == "direct",
    accountDeletion: AccountDeletionUiState = AccountDeletionUiState(),
    onRequestAccountDeletion: () -> Unit = {},
    onConfirmAccountDeletion: () -> Unit = {},
    onDismissAccountDeletion: () -> Unit = {},
    onSelectLanguage: ((AppLanguage) -> Unit)? = null,
    onSelectGoal: ((Int) -> Unit)? = null,
    onOpenNotifications: () -> Unit = {},
    /** Learning Loop «So'zlarim»: read once Profile is on screen; [force] from its refresh. */
    onLoadWords: (force: Boolean) -> Unit = {},
    onOpenWordReview: () -> Unit = {},
) {
    AssistantScreen(profileAssistantContext(state), bottomBar = true, showButton = false)
    var settingsOpen by rememberSaveable { mutableStateOf(false) }
    var languageOpen by rememberSaveable { mutableStateOf(false) }
    var goalOpen by rememberSaveable { mutableStateOf(false) }
    // Settings shares the Profile tab's Activity window, with no Dialog.
    // Notify the parent immediately so its floating navigation never covers it.
    val currentVisibilityCallback by rememberUpdatedState(onSettingsVisibilityChange)
    val setSettingsOpen: (Boolean) -> Unit = { open ->
        settingsOpen = open
        currentVisibilityCallback(open)
    }
    LaunchedEffect(settingsOpen) { currentVisibilityCallback(settingsOpen) }
    DisposableEffect(Unit) {
        onDispose { currentVisibilityCallback(false) }
    }
    LaunchedEffect(reportVisible) {
        if (reportVisible) setSettingsOpen(false)
    }
    var profileHsk30BookOpen by remember { mutableStateOf(false) }
    var profileHsk30LevelOpen by remember { mutableStateOf(false) }
    var identitiesOpen by remember { mutableStateOf(false) }
    var avatarEditorOpen by rememberSaveable { mutableStateOf(false) }
    val context = LocalContext.current
    var widgetInstalled by remember(context) { mutableStateOf(WidgetScheduler.hasWidgets(context)) }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        widgetInstalled = WidgetScheduler.hasWidgets(context)
        // A provider/browser round trip must not cancel the active link proof.
        if (identities.busyProvider == null) onLoadIdentities()
    }
    val appSettings = remember(context) { AppSettings(context) }
    val themeMode by appSettings.themeMode.collectAsState(initial = AppThemeMode.DEFAULT)
    val shakeToReport by appSettings.shakeToReport.collectAsState(initial = DEFAULT_SHAKE_TO_REPORT)
    val scope = rememberCoroutineScope()
    // Mistakes remains available from Practice; it is no longer a profile entry.
    val openSettings = {
        widgetInstalled = WidgetScheduler.hasWidgets(context)
        setSettingsOpen(true)
    }
    // Preserve the Profile scroll position when its Settings child replaces it.
    val profileListState = rememberLazyListState()

    if (!settingsOpen) {
        LaunchedEffect(Unit) { onLoadWords(false) }
        // Paid Pro sees the carousel after Friends; everyone else meets it
        // first, under the name, opening on the Pro card (owner, 2026-12-07).
        val paidPro = account.isPaid || state.profile?.subscription?.isPaid == true
        val promo: @Composable () -> Unit = {
            ProfilePromoCarousel(
                accountIsPaid = account.isPaid,
                state = state,
                checkoutAvailable = subscriptionCheckoutAvailable,
                onOpenHsk30 = {
                    when {
                        courseTrack == "hsk30" -> onOpenCourse()
                        hsk30 != null -> profileHsk30BookOpen = true
                    }
                },
                onOpenSubscription = onOpenSubscription,
                onStartTrial = onStartTrial,
                identities = identities,
                onConnectIdentity = { provider ->
                    identitiesOpen = true
                    onConnectIdentity(provider, context.authActivity())
                },
                startOnPro = !paidPro,
            )
        }
        HskSceneSurface(modifier = modifier.fillMaxSize()) {
        PullToRefreshBox(
            isRefreshing = state.isLoading,
            onRefresh = { if (!state.isLoading && !profileSaving && identities.busyProvider == null) onRefresh() },
            modifier = Modifier.fillMaxSize().testTag("profile-refresh"),
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxSize().testTag("profile-list"),
                state = profileListState,
                contentPadding = PaddingValues(
                    start = 16.dp,
                    end = 16.dp,
                    top = 6.dp,
                    // The tab bar floats over the list; logout must stay reachable.
                    bottom = 16.dp + LocalMainBottomInset.current,
                ),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                item {
                    ProfileToolbar(
                        onOpenSettings = openSettings,
                        onOpenNotifications = onOpenNotifications,
                        hints = hints,
                        onDismissHint = onDismissHint,
                    )
                }

                item {
                    ProfileHero(
                        account = account,
                        state = state,
                        onOpenAccount = { avatarEditorOpen = true },
                    )
                }
                if (!paidPro) item(key = "profile-promo") { promo() }
                state.words?.let { words ->
                    item(key = "profile-words") {
                        ProfileLearningWords(
                            words = words, loading = state.wordsLoading,
                            onRefresh = { onLoadWords(true) }, onReview = onOpenWordReview,
                        )
                    }
                }
                item(key = "profile-weekly-streak") { StreakCalendar(progress = courseProgress, dailyXp = dailyXp, onOpen = onOpenStreak) }
                item(key = "profile-friends") { ProfileFriendsLink(onOpenFriends, friendRequests, friendsOpen) }
                if (paidPro) item(key = "profile-promo") { promo() }
                item {
                    Achievements(
                        completedLessons = courseProgress?.completedLessons
                            ?: state.profile?.stats?.completedLessons ?: 0,
                        streak = courseProgress?.streak ?: state.profile?.stats?.streak ?: 0,
                    )
                }

                // Compiled only into the `direct` build; the Play flavour has a
                // no-op here, because Play updates the app itself.
                item { AppUpdateCard() }
                // `onOpenSupport` is the screen's "open this URL outside the app"
                // callback (MainActivity wires it to openExternal); the social row
                // needs exactly that and nothing support-specific.

                state.error?.let { error ->
                    item { ErrorPill(text = stringResource(error.messageRes), onClick = onRefresh) }
                }
                if (state.isLoading) {
                    item {
                        Box(Modifier.fillMaxWidth().padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
                            HskBrandLoader(compact = true)
                        }
                    }
                }
            }
        }
    }
    }

    if (settingsOpen) {
        ProfileSettingsScreen(
            account = account,
            state = state,
            settings = settings,
            themeMode = themeMode,
            dailyGoal = dailyGoal,
            notificationsEnabled = notificationsEnabled,
            courseTrack = courseTrack,
            showCourseVersion = hsk30Enabled || courseTrack == "hsk30",
            onDismiss = { setSettingsOpen(false) },
            onOpenLanguage = {
                if (onSelectLanguage != null) languageOpen = true
                else { setSettingsOpen(false); onOpenLanguage() }
            },
            onOpenCourseVersion = {
                setSettingsOpen(false)
                profileHsk30BookOpen = true
            },
            onSetThemeMode = { mode -> scope.launch { appSettings.setThemeMode(mode) } },
            onToggleNotifications = onToggleNotifications,
            widgetInstalled = widgetInstalled,
            looks = courseProgress?.widgetLooks,
            onOpenWidget = {
                widgetInstalled = WidgetScheduler.hasWidgets(context)
                setSettingsOpen(false)
                onOpenWidget()
            },
            onOpenGoal = {
                if (onSelectGoal != null) goalOpen = true
                else { setSettingsOpen(false); onOpenGoal() }
            },
            onOpenSupport = onOpenSupport,
            websiteOpening = websiteOpening,
            onReportProblem = { visibleDialogView ->
                // Capture the visible inline Settings page before leaving it.
                scope.launch {
                    val screenshot = captureReportScreen(visibleDialogView)
                    setSettingsOpen(false)
                    onReportProblem(screenshot)
                }
            },
            shakeToReport = shakeToReport,
            onSetShakeToReport = { enabled ->
                scope.launch { appSettings.setShakeToReport(enabled) }
            },
            onOpenAccount = {
                identitiesOpen = true
                onLoadIdentities()
            },
            onTerms = { onOpenSupport(BuildConfig.API_ORIGIN.trimEnd('/') + "/terms") },
            onPrivacyPolicy = { onOpenSupport(BuildConfig.API_ORIGIN.trimEnd('/') + "/privacy") },
            onDeleteAccount = { setSettingsOpen(false); onRequestAccountDeletion() },
            onPermissions = {
                val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${context.packageName}"))
                runCatching { context.startActivity(intent) }
            },
            onLogout = { setSettingsOpen(false); onLogout() },
            onUnlinkDevice = { setSettingsOpen(false); onUnlinkDevice() },
        )
    }

    // Profile and Settings share the native book-cover entry. The course-path
    // header retains its separate compact version/level selector.
    if (profileHsk30BookOpen && hsk30 != null) {
        ProfileHsk30BookEntryDialog(
            hsk30 = hsk30,
            currentTrack = courseTrack,
            onDismiss = { profileHsk30BookOpen = false },
            onUnlock = {
                profileHsk30BookOpen = false
                onUnlockHsk30()
            },
            onContinue = {
                profileHsk30BookOpen = false
                when {
                    !hsk30.access.featureEnabled -> Unit
                    !hsk30.access.allowed -> onUnlockHsk30()
                    hsk30.hasSavedHsk30 -> onSwitchCourseTrack("hsk30", null)
                    else -> profileHsk30LevelOpen = true
                }
            },
            onReturnHsk20 = {
                profileHsk30BookOpen = false
                onSwitchCourseTrack("hsk20", null)
            },
        )
    }
    if (profileHsk30LevelOpen && hsk30 != null) {
        Hsk30LevelChoiceDialog(
            levels = hsk30.liveLevels,
            onChoose = { level ->
                profileHsk30LevelOpen = false
                onSwitchCourseTrack("hsk30", level)
            },
            onDismiss = { profileHsk30LevelOpen = false },
        )
    }

    if (languageOpen && onSelectLanguage != null) {
        LanguagePicker(
            current = account.language,
            onPick = { languageOpen = false; onSelectLanguage(it) },
            onDismiss = { languageOpen = false },
        )
    }
    if (goalOpen && onSelectGoal != null) {
        DailyGoalPicker(
            current = dailyGoal,
            onPick = { goalOpen = false; onSelectGoal(it) },
            onDismiss = { goalOpen = false },
        )
    }

    if (identitiesOpen || avatarEditorOpen) {
        IdentitiesSheet(
            profileOnly = avatarEditorOpen,
            state = identities,
            profile = state.profile,
            savingProfile = profileSaving,
            profileError = state.error,
            onSaveProfile = onSaveProfile,
            onConnect = onConnectIdentity,
            onDisconnect = onDisconnectIdentity,
            onBrowserUrlOpened = onIdentitiesBrowserOpened,
            onExternalLaunchFailed = onIdentityExternalLaunchFailed,
            onCancelConnection = onCancelIdentityConnection,
            onReopenTelegram = onReopenIdentityTelegram,
            onDismiss = { identitiesOpen = false; avatarEditorOpen = false },
        )
    }

    if (accountDeletion.isOpen) {
        AccountDeletionDialog(
            state = accountDeletion,
            onConfirm = onConfirmAccountDeletion,
            onRetry = onRequestAccountDeletion,
            onDismiss = onDismissAccountDeletion,
            onOpenWeb = {
                onDismissAccountDeletion()
                onOpenSupport(BuildConfig.API_ORIGIN.trimEnd('/') + "/account-deletion")
            },
        )
    }

}

@Composable
internal fun ProfileToolbar(
    onOpenSettings: () -> Unit,
    onOpenNotifications: () -> Unit,
    hints: List<AndroidHintDto>,
    onDismissHint: (String) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = stringResource(R.string.hsk_common_navigation_profile),
            fontSize = 22.sp,
            fontWeight = FontWeight.Bold,
            color = PompColors.Ink,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        SectionHint(hints = hints, section = "profile", onDismiss = onDismissHint)
        Box(
            modifier = Modifier.size(PompSpacing.XXXLarge).clickable(role = Role.Button, onClick = onOpenNotifications),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                Icons.Filled.Notifications,
                contentDescription = stringResource(R.string.hsk_common_desktopA11y_notifications),
                tint = PompColors.InkSecondary,
                modifier = Modifier.size(23.dp),
            )
        }
        Box(
            modifier = Modifier.size(48.dp).clickable(role = Role.Button, onClick = onOpenSettings),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                Icons.Filled.Settings,
                contentDescription = stringResource(R.string.profile_mini_settings),
                tint = PompColors.InkSecondary,
                modifier = Modifier.size(23.dp),
            )
        }
    }
}

private fun profileExpiryText(raw: String): String {
    val instant = runCatching { serverInstant(raw) }.getOrNull() ?: return raw.take(10)
    val formatter = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.getDefault())
    return formatter.withZone(LearnerZone.current()).format(instant)
}

@Composable
private fun ProfileHero(
    account: LinkedAccount,
    state: ProfileUiState,
    onOpenAccount: () -> Unit,
) {
    val profile = state.profile
    val customAvatar = profileAvatarDrawable(profile?.user?.avatarKey.orEmpty())
    val editLabel = stringResource(R.string.profile_account_avatar)
    val nickname = profile?.user?.name?.takeIf { it.isNotBlank() }
        ?: account.displayName.takeIf { it.isNotBlank() }
        ?: "HSK AI"
    Column(
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Surface(
            onClick = onOpenAccount,
            color = if (customAvatar != null) PompColors.GoldSoft else PompColors.Cinnabar,
            shape = RoundedCornerShape(28.dp),
            modifier = Modifier.size(124.dp).testTag("profile-edit-avatar")
                .semantics { contentDescription = editLabel },
        ) {
            Box(contentAlignment = Alignment.Center) {
                if (customAvatar != null) {
                    Image(painterResource(customAvatar), null, Modifier.fillMaxSize().padding(6.dp))
                } else {
                    Text(
                        profile?.user?.avatar?.takeIf { it.isNotBlank() }
                            ?: account.displayName.split(" ").filter { it.isNotBlank() }.take(2)
                                .joinToString("") { it.take(1).uppercase() }.ifBlank { "HSK" },
                        color = PompColors.Paper, style = MaterialTheme.typography.headlineSmall,
                    )
                }
                Surface(
                    modifier = Modifier.align(Alignment.BottomEnd).padding(5.dp).size(24.dp),
                    color = PompColors.CardSurface,
                    shape = RoundedCornerShape(8.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.Edit, null, tint = PompColors.Ink, modifier = Modifier.size(14.dp))
                    }
                }
            }
        }
        Text(nickname, fontSize = 20.sp, fontWeight = FontWeight.Bold, color = PompColors.Ink,
            maxLines = 2, overflow = TextOverflow.Ellipsis)
        AccessPill(
            isPaid = profile?.subscription?.isPaid == true || account.isPaid,
            trialActive = state.trial?.active == true,
            modifier = Modifier.testTag("profile-access-badge"),
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AvatarNoteSheet(onDismiss: () -> Unit) {
    val sheetState = rememberModalBottomSheetState()
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState, containerColor = PompColors.PaperRaised) {
        Text(
            text = stringResource(R.string.hsk_course_android_profile_avatar_edit_note),
            style = MaterialTheme.typography.bodyLarge,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 20.dp),
        )
    }
}

@Composable
private fun DailyGoalCard(dailyXp: Int, dailyGoal: Int, onOpenGoal: () -> Unit) {
    val remaining = (dailyGoal - dailyXp).coerceAtLeast(0)
    val percent = if (dailyGoal > 0) ((dailyXp.toFloat() / dailyGoal) * 100).toInt().coerceIn(0, 100) else 0
    HskGlassSurface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(18.dp),
        shadowElevation = 8.dp,
    ) {
        Row(modifier = Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            GoalRing(dailyXp = dailyXp, dailyGoal = dailyGoal, onClick = onOpenGoal, size = 58.dp)
            Column(modifier = Modifier.weight(1f).padding(start = 14.dp)) {
                Text(stringResource(R.string.profile_goal_title), style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
                Text(stringResource(R.string.profile_goal_body, dailyXp, dailyGoal, remaining), style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary)
                Text(stringResource(R.string.profile_goal_percent, percent), style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary)
            }
        }
    }
}

@Composable
private fun StatsGrid(state: ProfileUiState) {
    val stats = state.profile?.stats
    HskGlassSurface(
        modifier = Modifier.fillMaxWidth(),
        shape = PompShapes.Large,
        shadowElevation = 2.dp,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Small, vertical = PompSpacing.Large),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            StatMetric(stringResource(R.string.hsk_course_xp), (stats?.xp ?: 0).toString(), Modifier.weight(1f))
            StatMetric(stringResource(R.string.hsk_common_desktopA11y_courseNavigation), (stats?.completedLessons ?: 0).toString(), Modifier.weight(1f))
            StatMetric(stringResource(R.string.profile_mistakes), (stats?.mistakes ?: 0).toString(), Modifier.weight(1f))
        }
    }
}

@Composable
private fun StatMetric(label: String, value: String, modifier: Modifier = Modifier) {
    Column(modifier = modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        Text(value, style = MaterialTheme.typography.headlineSmall, color = PompColors.Ink)
        Text(
            label,
            style = MaterialTheme.typography.bodySmall,
            color = PompColors.InkSecondary,
            maxLines = 1,
            textAlign = TextAlign.Center,
        )
    }
}

@Composable
private fun ProfileFriendsLink(onOpenFriends: () -> Unit, friendRequests: Int, friendsOpen: Boolean) {
    Surface(
        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
        shape = RoundedCornerShape(12.dp),
        color = PompColors.CardSurface.copy(alpha = 0.92f),
        border = BorderStroke(1.dp, PompColors.Divider),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().clickable(onClick = onOpenFriends)
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Filled.People, contentDescription = null, tint = PompColors.JadeInk, modifier = Modifier.size(19.dp))
            Spacer(Modifier.width(9.dp))
            Text(stringResource(R.string.profile_friends), fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                color = PompColors.Ink)
            if (friendsOpen) HskNewLabel("friends")
            Spacer(Modifier.weight(1f))
            FriendRequestBadge(friendRequests)
            SettingsChevron()
        }
    }
}

@Composable
private fun ProfileQuickLinkRow(
    icon: ImageVector,
    title: String,
    subtitle: String?,
    iconTint: Color,
    onClick: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 60.dp)
            .clickable(onClick = onClick)
            .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Large),
    ) {
        Icon(icon, contentDescription = null, tint = iconTint, modifier = Modifier.size(22.dp))
        Column(Modifier.weight(1f)) {
            Text(title, color = PompColors.Ink, style = MaterialTheme.typography.bodyLarge)
            if (!subtitle.isNullOrBlank()) {
                Text(subtitle, color = PompColors.InkSecondary, style = MaterialTheme.typography.bodySmall)
            }
        }
        SettingsChevron()
    }
}

@Composable
// Not private: the update card is compiled per flavour and reaches for this
// so that it looks like every other row here rather than inventing a
// second visual language for one message.
internal fun ProfileActionCard(icon: ImageVector, iconBackground: Color, iconTint: Color, title: String, subtitle: String?, onClick: () -> Unit, modifier: Modifier = Modifier) {
    HskGlassSurface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        shadowElevation = 7.dp,
        onClick = onClick,
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(13.dp)) {
            Surface(color = iconBackground, shape = RoundedCornerShape(13.dp), modifier = Modifier.size(46.dp)) {
                Box(contentAlignment = Alignment.Center) { Icon(icon, contentDescription = null, tint = iconTint, modifier = Modifier.size(22.dp)) }
            }
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.Center) {
                Text(title, color = PompColors.Ink, fontSize = 15.sp, fontWeight = FontWeight.Medium)
                if (!subtitle.isNullOrBlank()) {
                    Spacer(Modifier.height(2.dp)); Text(subtitle, color = PompColors.InkSecondary, fontSize = 12.sp)
                }
            }
            Icon(Icons.Filled.ChevronRight, contentDescription = null, tint = PompColors.InkDisabled, modifier = Modifier.size(20.dp))
        }
    }
}

@Composable
private fun AccessPill(isPaid: Boolean, trialActive: Boolean = false, modifier: Modifier = Modifier) {
    val active = isPaid || trialActive
    Surface(
        // Keep the crown and label; an oversized brown pill is not a profile card.
        color = if (active) Color.Transparent else PompColors.PaperRaised,
        shape = RoundedCornerShape(999.dp),
        border = if (active) null else BorderStroke(1.dp, PompColors.Divider),
        modifier = modifier,
    ) {
        Row(
            modifier = if (active) Modifier else Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            if (isPaid) HskProCrownBadge(size = 15.dp)
            Text(
                text = when {
                    isPaid -> "Pro"
                    trialActive -> stringResource(R.string.profile_access_trial)
                    else -> stringResource(R.string.synced_access_free)
                },
                style = MaterialTheme.typography.labelMedium,
                color = if (active) PompColors.GoldInk else PompColors.InkSecondary,
                maxLines = 1,
            )
        }
    }
}

@Composable
private fun LevelLeaguePill(level: String, league: String) {
    Surface(color = PompColors.CinnabarSoft, shape = RoundedCornerShape(999.dp)) {
        Text(if (league.isBlank()) level else "$level · $league", style = MaterialTheme.typography.labelLarge, color = PompColors.CinnabarDark, modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp))
    }
}

private enum class ProfileSettingsPage { ROOT, APPEARANCE, NOTIFICATIONS, PRIVACY, WIDGETS }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ProfileSettingsScreen(
    account: LinkedAccount,
    state: ProfileUiState,
    settings: ProfileSettingsState,
    themeMode: AppThemeMode,
    dailyGoal: Int,
    notificationsEnabled: Boolean,
    courseTrack: String,
    showCourseVersion: Boolean,
    onDismiss: () -> Unit,
    onOpenLanguage: () -> Unit,
    onOpenCourseVersion: () -> Unit,
    onSetThemeMode: (AppThemeMode) -> Unit,
    onToggleNotifications: (Boolean) -> Unit,
    widgetInstalled: Boolean,
    looks: WidgetLooksDto?,
    onOpenWidget: () -> Unit,
    onOpenGoal: () -> Unit,
    onOpenSupport: (String) -> Unit,
    websiteOpening: Boolean,
    onReportProblem: (View) -> Unit,
    shakeToReport: Boolean,
    onSetShakeToReport: (Boolean) -> Unit,
    onOpenAccount: () -> Unit,
    onTerms: () -> Unit,
    onPrivacyPolicy: () -> Unit,
    onDeleteAccount: () -> Unit,
    onPermissions: () -> Unit,
    onLogout: () -> Unit,
    onUnlinkDevice: () -> Unit,
) {
    val supportUrl = state.profile?.supportUrl.orEmpty()
    var confirmUnlink by remember { mutableStateOf(false) }
    var page by rememberSaveable { mutableStateOf(ProfileSettingsPage.ROOT) }
    val pageState = rememberSaveableStateHolder()
    // ALR-31: the time in use may be learned from study days, so it is read here.
    val studyTimeGate = LocalStudyTimeGate.current
    var studyTime by remember { mutableStateOf<StudyTimeDto?>(null) }
    var choosingStudyTime by remember { mutableStateOf(false) }
    LaunchedEffect(studyTimeGate) { studyTime = studyTimeGate?.send(StudyTimes.show()) }
    // E13: the widget has a card of its own until one is on the home screen.
    val widgetCard = !widgetInstalled && LocalReminderOptin.current?.open == true
    // E15: the widget's row opens its Pandas; a server without them leaves the row as it was.
    val scenes = looks?.takeIf(WidgetScenes::known)
    LaunchedEffect(scenes == null) {
        if (scenes == null && page == ProfileSettingsPage.WIDGETS) page = ProfileSettingsPage.ROOT
    }
    // This is a normal child page of Profile, so it shares the Activity window
    // and its already-applied status bar inset instead of spawning a Dialog.
    BackHandler {
        if (page == ProfileSettingsPage.ROOT) onDismiss()
        else page = ProfileSettingsPage.ROOT
    }
    val view = LocalView.current
    Surface(modifier = Modifier.fillMaxSize().testTag("profile-settings-surface"), color = PompColors.Paper) {
        Column(Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Surface(
                    color = PompColors.CardSurface,
                    shape = CircleShape,
                    border = BorderStroke(1.dp, PompColors.Divider),
                    modifier = Modifier.size(48.dp).clickable(role = Role.Button) {
                        if (page == ProfileSettingsPage.ROOT) onDismiss()
                        else page = ProfileSettingsPage.ROOT
                    },
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = stringResource(R.string.hsk_common_action_back),
                            tint = PompColors.Ink,
                            modifier = Modifier.size(22.dp),
                        )
                    }
                }
                Column(Modifier.weight(1f)) {
                    Text(
                        stringResource(when (page) {
                            ProfileSettingsPage.ROOT -> R.string.profile_mini_settings
                            ProfileSettingsPage.APPEARANCE -> R.string.profile_appearance
                            ProfileSettingsPage.NOTIFICATIONS -> R.string.hsk_course_notif
                            ProfileSettingsPage.PRIVACY -> R.string.profile_privacy_security
                            ProfileSettingsPage.WIDGETS -> R.string.widget_scenes_title
                        }),
                        color = PompColors.Ink,
                        fontSize = 21.sp,
                        fontWeight = FontWeight.SemiBold,
                    )

                }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(PompColors.Divider))
            pageState.SaveableStateProvider(page) {
                if (page == ProfileSettingsPage.WIDGETS) {
                    if (scenes != null) WidgetScenesPage(scenes, canAdd = !widgetInstalled, onAdd = onOpenWidget,
                        modifier = Modifier.weight(1f))
                } else LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxWidth().navigationBarsPadding()
                        .testTag("profile-settings-scroll"),
                    contentPadding = PaddingValues(start = 18.dp, top = 16.dp, end = 18.dp, bottom = 28.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    if (page == ProfileSettingsPage.ROOT) {
                        item {
                            SettingsGroup(stringResource(R.string.profile_settings_section_learning)) {
                                ProfileSettingsItem(Icons.Filled.Language, stringResource(R.string.hsk_course_lang),
                                    stringResource(account.language.labelRes()), !settings.isBusy, onClick = onOpenLanguage)
                                if (showCourseVersion) {
                                    ProfileSettingsDivider()
                                    ProfileSettingsItem(Icons.Filled.TrackChanges, stringResource(R.string.hsk_course_course_picker_version),
                                        if (courseTrack == "hsk30") "HSK 3.0" else "HSK 2.0", true, onClick = onOpenCourseVersion)
                                }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.Alarm, stringResource(R.string.hsk_course_pwa_settings_study_time),
                                    studyTime?.let { StudyTimes.clock(it.time) ?: stringResource(R.string.hsk_course_study_time_by_panda) },
                                    true, new = "study-time") { choosingStudyTime = true }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.TrackChanges, stringResource(R.string.profile_mini_daily_goal),
                                    "$dailyGoal XP", true, onClick = onOpenGoal)
                            }
                        }
                        item {
                            SettingsGroup(stringResource(R.string.profile_settings_section_app)) {
                                ProfileSettingsItem(Icons.Filled.Settings, stringResource(R.string.profile_appearance),
                                    stringResource(themeMode.labelRes()), true) { page = ProfileSettingsPage.APPEARANCE }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.Notifications, stringResource(R.string.hsk_course_notif),
                                    stringResource(if (notificationsEnabled) R.string.profile_notifications_status_on else R.string.profile_notifications_status_off),
                                    true) { page = ProfileSettingsPage.NOTIFICATIONS }
                                if (!widgetCard) {
                                    ProfileSettingsDivider()
                                    ProfileSettingsItem(Icons.Filled.Widgets, stringResource(R.string.profile_widgets),
                                        stringResource(if (widgetInstalled) R.string.profile_widget_installed else R.string.profile_widget_not_installed),
                                        true, new = "widgets") { if (scenes != null) page = ProfileSettingsPage.WIDGETS else onOpenWidget() }
                                }
                            }
                        }
                        if (widgetCard) item {
                            Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                                SettingsHeading(stringResource(R.string.profile_widgets))
                                WidgetCard(onOpenWidget)
                                if (scenes != null) SettingsRows {
                                    ProfileSettingsItem(Icons.Filled.Widgets, stringResource(R.string.widget_scenes_title),
                                        "${WidgetScenes.open(scenes).size}/${WidgetScenes.ART.size}", true, new = "widgets") { page = ProfileSettingsPage.WIDGETS }
                                }
                            }
                        }
                        item {
                            SettingsGroup(stringResource(R.string.profile_settings_section_account)) {
                                ProfileSettingsItem(Icons.Filled.PersonOutline, stringResource(R.string.profile_account_title), null, true, onClick = onOpenAccount)
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.Lock, stringResource(R.string.profile_privacy_security), null, true) {
                                    page = ProfileSettingsPage.PRIVACY
                                }
                            }
                        }
                        item {
                            SettingsGroup(stringResource(R.string.hsk_course_help)) {
                                ProfileSettingsItem(Icons.Filled.Language, stringResource(R.string.hsk_common_action_openWebsite),
                                    if (websiteOpening) stringResource(R.string.hsk_common_state_loading) else null,
                                    !websiteOpening) { onOpenSupport("https://hskai.app/${account.language.backendCode}/") }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.AutoMirrored.Filled.HelpOutline, stringResource(R.string.profile_support),
                                    null, supportUrl.isNotBlank()) { onOpenSupport(supportUrl) }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.WarningAmber, stringResource(R.string.bug_report_title), null, true) { onReportProblem(view) }
                                ProfileSettingsDivider()
                                Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Text(stringResource(R.string.bug_report_shake), color = PompColors.Ink,
                                        style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                                    Switch(checked = shakeToReport, onCheckedChange = onSetShakeToReport)
                                }
                            }
                        }
                        item { settings.error?.let { ErrorPill(stringResource(it.messageRes)) } }
                        item {
                            OutlinedButton(onClick = onLogout, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                                shape = RoundedCornerShape(16.dp)) {
                                Text(stringResource(R.string.hsk_common_action_logout), color = PompColors.Ink)
                            }
                        }
                        item { SocialLinksRow(onOpen = onOpenSupport) }
                        item {
                            Text(stringResource(R.string.profile_app_version) + " " + BuildConfig.VERSION_NAME,
                                color = PompColors.InkSecondary, style = MaterialTheme.typography.labelMedium,
                                modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
                        }
                    }
                    if (page == ProfileSettingsPage.APPEARANCE) {
                        item {
                            SettingsRows {
                                AppThemeMode.entries.forEach { mode ->
                                    MiniSettingsRow(Icons.Filled.Settings, stringResource(mode.labelRes()), true, { onSetThemeMode(mode) }) {
                                        if (mode == themeMode) Text("✓", color = PompColors.Cinnabar, fontSize = 20.sp)
                                    }
                                    if (mode != AppThemeMode.entries.last()) ProfileSettingsDivider()
                                }
                            }
                        }
                    }
                    if (page == ProfileSettingsPage.NOTIFICATIONS) {
                        item {
                            SettingsRows {
                                Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                    Text(stringResource(R.string.profile_notifications_category_study), color = PompColors.Ink,
                                        style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                                    Switch(checked = notificationsEnabled, onCheckedChange = onToggleNotifications)
                                }
                                Text(stringResource(R.string.profile_notifications_category_study_desc),
                                    color = PompColors.InkSecondary, style = MaterialTheme.typography.bodyMedium,
                                    modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 16.dp))
                            }
                        }
                        item { settings.studyError?.let { ErrorPill(stringResource(it.messageRes)) } }
                    }
                    if (page == ProfileSettingsPage.PRIVACY) {
                        item {
                            SettingsRows {
                                ProfileSettingsItem(Icons.Filled.Lock, stringResource(R.string.profile_terms_of_use), null, true, onClick = onTerms)
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.Lock, stringResource(R.string.profile_privacy_policy), null, true, onClick = onPrivacyPolicy)
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.Settings, stringResource(R.string.profile_app_permissions), null, true, onClick = onPermissions)
                            }
                        }
                        item {
                            SettingsRows {
                                ProfileSettingsItem(Icons.Filled.PersonOutline, stringResource(R.string.profile_unlink_device), null, true) { confirmUnlink = true }
                                ProfileSettingsDivider()
                                ProfileSettingsItem(Icons.Filled.PersonOutline, stringResource(R.string.profile_delete_account), null, true, onClick = onDeleteAccount)
                            }
                        }
                    }
                }
            }
        }
    }
    if (choosingStudyTime) {
        StudyTimeSheet(
            place = StudyTimes.SETTINGS,
            selected = StudyTimes.chosen(studyTime),
            onSaved = {
                studyTime = it
                choosingStudyTime = false
            },
            onDismiss = { choosingStudyTime = false },
        )
    }
    if (confirmUnlink) {
        HskCenteredModal(
            onDismissRequest = { confirmUnlink = false },
            title = stringResource(R.string.profile_unlink_device),
            subtitle = stringResource(R.string.profile_unlink_explain),
            icon = Icons.Filled.WarningAmber,
            tone = HskModalTone.DESTRUCTIVE,
            centeredHeader = true,
            footer = {
                HskModalDestructiveButton(
                    text = stringResource(R.string.profile_unlink_device),
                    onClick = {
                        confirmUnlink = false
                        onUnlinkDevice()
                    },
                )
                HskModalSecondaryButton(
                    text = stringResource(R.string.action_cancel),
                    onClick = { confirmUnlink = false },
                )
            },
        )
    }
}

@Composable
private fun SettingsRows(content: @Composable ColumnScope.() -> Unit) {
    Surface(color = PompColors.CardSurface, shape = RoundedCornerShape(20.dp),
        border = BorderStroke(1.dp, PompColors.Divider), modifier = Modifier.fillMaxWidth()) {
        Column(content = content)
    }
}

@Composable
private fun SettingsGroup(title: String, content: @Composable ColumnScope.() -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        SettingsHeading(title)
        SettingsRows(content)
    }
}

@Composable
private fun SettingsHeading(title: String) {
    Text(title, color = PompColors.InkSecondary, style = MaterialTheme.typography.labelLarge,
        modifier = Modifier.padding(start = 14.dp))
}

@Composable
private fun ProfileSettingsItem(
    icon: ImageVector,
    label: String,
    summary: String?,
    enabled: Boolean,
    /** Names a new entry for [HskNewLabel]. */
    new: String? = null,
    onClick: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 68.dp)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Surface(color = PompColors.CinnabarSoft, shape = RoundedCornerShape(12.dp), modifier = Modifier.size(38.dp)) {
            Box(contentAlignment = Alignment.Center) {
                Icon(icon, contentDescription = null, tint = PompColors.CinnabarInk, modifier = Modifier.size(19.dp))
            }
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                label,
                color = PompColors.Ink,
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
            )
            summary?.takeIf { it.isNotBlank() }?.let {
                Text(
                    it,
                    color = PompColors.InkSecondary,
                    fontSize = 12.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        if (new != null) HskNewLabel(new, toStart = true)
        if (enabled) SettingsChevron()
    }
}

@Composable
private fun ProfileSettingsDivider() {
    Box(
        Modifier
            .fillMaxWidth()
            .padding(start = 64.dp, end = 14.dp)
            .height(1.dp)
            .background(PompColors.Divider),
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun NotificationsCategoriesSheet(
    enabled: Boolean,
    onOpenStudy: () -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState, containerColor = PompColors.Paper) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp).padding(bottom = 28.dp)) {
            Text(stringResource(R.string.hsk_course_notif), color = PompColors.Ink, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(14.dp))
            Surface(
                color = PompColors.CardSurface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, PompColors.Divider),
                modifier = Modifier.fillMaxWidth(),
            ) {
                MiniSettingsRow(Icons.Filled.Notifications, stringResource(R.string.profile_notifications_category_study), true, onOpenStudy) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            stringResource(if (enabled) R.string.profile_notifications_status_on else R.string.profile_notifications_status_off),
                            color = PompColors.InkDisabled,
                            fontSize = 12.sp,
                        )
                        Spacer(Modifier.width(4.dp)); SettingsChevron()
                    }
                }
            }
            Text(
                stringResource(R.string.profile_notifications_category_study_desc),
                color = PompColors.InkSecondary,
                fontSize = 12.sp,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp),
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun StudyReminderSettingsSheet(
    enabled: Boolean,
    onToggle: (Boolean) -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState, containerColor = PompColors.Paper) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp).padding(bottom = 28.dp)) {
            Text(
                stringResource(R.string.profile_notifications_category_study),
                color = PompColors.Ink,
                fontSize = 20.sp,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                stringResource(R.string.profile_notifications_detail_intro),
                color = PompColors.InkSecondary,
                fontSize = 13.sp,
                modifier = Modifier.padding(top = 5.dp, bottom = 14.dp),
            )
            Surface(
                color = PompColors.CardSurface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, PompColors.Divider),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        stringResource(R.string.profile_notifications_category_study),
                        color = PompColors.Ink,
                        fontSize = 14.sp,
                        modifier = Modifier.weight(1f),
                    )
                    Switch(
                        checked = enabled,
                        onCheckedChange = onToggle,
                        colors = SwitchDefaults.colors(
                            checkedThumbColor = Color.White,
                            checkedTrackColor = PompColors.Jade,
                            uncheckedThumbColor = Color.White,
                            uncheckedTrackColor = PompColors.InkDisabled,
                            uncheckedBorderColor = Color.Transparent,
                        ),
                    )
                }
            }
            if (enabled) {
                Column(Modifier.padding(horizontal = 8.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    NotificationBullet(stringResource(R.string.profile_notifications_goal))
                    NotificationBullet(stringResource(R.string.profile_notifications_streak))
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PrivacySecuritySheet(
    onTerms: () -> Unit,
    onPrivacyPolicy: () -> Unit,
    onDeleteAccount: () -> Unit,
    onPermissions: () -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState, containerColor = PompColors.Paper) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp).padding(bottom = 28.dp)) {
            Text(stringResource(R.string.profile_privacy_security), color = PompColors.Ink, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(14.dp))
            Surface(
                color = PompColors.CardSurface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, PompColors.Divider),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column {
                    MiniSettingsRow(Icons.Filled.Lock, stringResource(R.string.profile_terms_of_use), true, onTerms) { SettingsChevron() }
                    ProfileSettingsDivider()
                    MiniSettingsRow(Icons.Filled.Lock, stringResource(R.string.profile_privacy_policy), true, onPrivacyPolicy) { SettingsChevron() }
                    ProfileSettingsDivider()
                    MiniSettingsRow(Icons.Filled.PersonOutline, stringResource(R.string.profile_delete_account), true, onDeleteAccount) { SettingsChevron() }
                    ProfileSettingsDivider()
                    MiniSettingsRow(Icons.Filled.Settings, stringResource(R.string.profile_app_permissions), true, onPermissions) { SettingsChevron() }
                }
            }
            Text(
                stringResource(R.string.profile_app_permissions_desc),
                color = PompColors.InkSecondary,
                fontSize = 12.sp,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp),
            )
            Text(
                stringResource(R.string.profile_security_note),
                color = PompColors.InkSecondary,
                fontSize = 12.sp,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            )
        }
    }
}

/** HSK AI rasmiy sahifalari, Mini App profilidagi qator bilan bir xil. */
internal val SOCIAL_LINKS = listOf(
    Triple("Instagram", R.drawable.ic_brand_instagram, "https://www.instagram.com/hskai.app"),
    Triple("TikTok", R.drawable.ic_brand_tiktok, "https://www.tiktok.com/@hskai.app"),
    Triple("YouTube", R.drawable.ic_brand_youtube, "https://youtube.com/@hskai_app"),
)

/**
 * Links to the official HSK AI pages.
 *
 * The marks are drawn untinted, in the brands' own colours, the same way the
 * Mini App renders them: three identical grey glyphs in a row are read as one
 * button repeated, not as three destinations.
 *
 * Internal rather than private so the row can be tested on its own: inside the
 * profile's LazyColumn it is off-screen and never composed, so a test of the
 * whole screen could not reach it.
 */
@Composable
internal fun SocialLinksRow(onOpen: (String) -> Unit) {
    Column(modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) {
        Text(
            stringResource(R.string.profile_social_title),
            color = PompColors.InkSecondary,
            fontSize = 13.sp,
            modifier = Modifier.padding(start = 2.dp, bottom = 8.dp),
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            SOCIAL_LINKS.forEach { (label, icon, url) ->
                Surface(
                    color = PompColors.CardSurface,
                    shape = RoundedCornerShape(15.dp),
                    border = BorderStroke(1.dp, PompColors.Divider),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 54.dp)
                        .clickable { onOpen(url) },
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Image(
                            painter = painterResource(icon),
                            contentDescription = label,
                            modifier = Modifier.size(26.dp),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun MiniSettingsRow(icon: ImageVector, label: String, enabled: Boolean, onClick: () -> Unit, trailing: @Composable () -> Unit) {
    Row(modifier = Modifier.fillMaxWidth().clickable(enabled = enabled, onClick = onClick).padding(14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Icon(icon, contentDescription = null, tint = if (enabled) PompColors.InkSecondary else PompColors.InkDisabled, modifier = Modifier.size(19.dp))
        Text(label, color = if (enabled) PompColors.Ink else PompColors.InkDisabled, fontSize = 14.sp, modifier = Modifier.weight(1f))
        trailing()
    }
}

@Composable private fun NotificationBullet(text: String) { Text("• $text", color = PompColors.InkSecondary, fontSize = 12.sp, lineHeight = 17.sp) }
@Composable private fun SettingsChevron() { Icon(Icons.Filled.ChevronRight, contentDescription = null, tint = PompColors.InkDisabled, modifier = Modifier.size(17.dp)) }

@Composable
private fun ErrorPill(text: String, onClick: (() -> Unit)? = null) {
    val modifier = if (onClick == null) Modifier.fillMaxWidth() else Modifier.fillMaxWidth().clickable(onClick = onClick)
    Surface(color = PompColors.FlameSoft, shape = RoundedCornerShape(12.dp), modifier = modifier) {
        Text(text, color = PompColors.FlameInk, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp))
    }
}

internal fun com.pomp.hskai.core.i18n.AppLanguage.labelRes(): Int = when (this) {
    com.pomp.hskai.core.i18n.AppLanguage.UZBEK -> R.string.language_uz
    com.pomp.hskai.core.i18n.AppLanguage.RUSSIAN -> R.string.language_ru
    com.pomp.hskai.core.i18n.AppLanguage.TAJIK -> R.string.language_tj
}

private fun AppThemeMode.labelRes(): Int = when (this) {
    AppThemeMode.LIGHT -> R.string.profile_theme_light
    AppThemeMode.DARK -> R.string.profile_theme_dark
    AppThemeMode.SYSTEM -> R.string.profile_theme_system
}

private fun AppThemeMode.descriptionRes(): Int = when (this) {
    AppThemeMode.LIGHT -> R.string.profile_theme_light_subtitle
    AppThemeMode.DARK -> R.string.profile_theme_dark_subtitle
    AppThemeMode.SYSTEM -> R.string.profile_theme_system_subtitle
}
