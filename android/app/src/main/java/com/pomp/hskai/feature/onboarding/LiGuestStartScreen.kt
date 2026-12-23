package com.pomp.hskai.feature.onboarding

import android.animation.ValueAnimator
import android.os.Build
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.feature.auth.LanguageSwitch
import com.pomp.hskai.data.api.AndroidOnboardingStatusDto
import com.pomp.hskai.data.repository.OnboardingRepository
import com.pomp.hskai.feature.optin.LocalReminderOptin
import com.pomp.hskai.feature.profile.ProfileUiState

private enum class GuestEntry { CHOOSE, QUESTIONS, SIGNUP, LOGIN }

/** The provider content is the same native LinkScreen used outside Li. */
@Composable
internal fun LiGuestEntry(
    repository: OnboardingRepository,
    preview: AndroidOnboardingStatusDto,
    initialDraft: GuestLiDraft?,
    owner: ViewModelStoreOwner,
    language: AppLanguage,
    onLanguageSelected: (AppLanguage) -> Unit,
    saveDraft: suspend (GuestLiDraft) -> Unit,
    provider: @Composable (signup: Boolean, onBack: () -> Unit) -> Unit,
) {
    var entry by rememberSaveable { mutableStateOf(if (initialDraft == null) GuestEntry.CHOOSE else GuestEntry.SIGNUP) }
    val model: OnboardingViewModel = viewModel(
        viewModelStoreOwner = owner, key = "guest-li",
        factory = OnboardingViewModel.Factory(
            repository, language.backendCode, preview, initialDraft,
            onGuestReady = { draft -> saveDraft(draft); entry = GuestEntry.SIGNUP },
        ),
    )
    val flow by model.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val optin = LocalReminderOptin.current
    when (entry) {
        GuestEntry.CHOOSE -> LiGuestStartScreen(language, onLanguageSelected,
            onFirstTime = { entry = GuestEntry.QUESTIONS },
            onExistingAccount = { entry = GuestEntry.LOGIN })
        GuestEntry.LOGIN -> provider(false) { entry = GuestEntry.CHOOSE }
        GuestEntry.SIGNUP -> provider(true) { model.back(); entry = GuestEntry.QUESTIONS }
        GuestEntry.QUESTIONS -> if (!flow.ui.liEnabled) provider(false) { entry = GuestEntry.CHOOSE } else LiOnboardingChoices(
            state = flow.ui, profile = ProfileUiState(), onGoal = model::selectGoal,
            onMinutes = model::selectDailyMinutes, onFocus = model::selectFocus, onStreak = model::selectStreak,
            onTrack = model::selectTrack, onLevel = model::selectLevel,
            onBack = { if (flow.ui.liScene == LiOnboardingScene.Hello) entry = GuestEntry.CHOOSE else model.back() },
            onNext = { model.next { context.onboardingAsks(optin) } }, onFinish = {}, onTrial = {}, onRetryTrial = {}, guestEntry = true,
        )
    }
}

@Composable
internal fun LiGuestStartScreen(
    language: AppLanguage,
    onLanguageSelected: (AppLanguage) -> Unit,
    onFirstTime: () -> Unit,
    onExistingAccount: () -> Unit,
) {
    HskSceneSurface(Modifier.fillMaxSize()) {
        BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
            val short = maxHeight <= 700.dp
            val horizontal = if (maxWidth <= 360.dp) 16.dp else 24.dp
            val buttonShape = RoundedCornerShape(13.dp)
            Column(Modifier.widthIn(max = 520.dp).fillMaxSize()) {
                Row(Modifier.fillMaxWidth().padding(start = horizontal, end = horizontal, top = 16.dp), horizontalArrangement = Arrangement.End) {
                    LanguageSwitch(language, onLanguageSelected)
                }
                Box(Modifier.weight(1f)) {
                    LiCenterScene(stringResource(R.string.li_copy_accounttitle), LiPandaPose.Think,
                        short = short, halo = PompColors.CinnabarSoft, question = true)
                }
                Column(Modifier.fillMaxWidth().padding(start = horizontal, end = horizontal, bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Button(
                        onClick = onFirstTime, modifier = Modifier.fillMaxWidth().heightIn(min = 54.dp), shape = buttonShape,
                        colors = ButtonDefaults.buttonColors(containerColor = PompColors.Cinnabar, contentColor = PompColors.OnCinnabar),
                    ) { Text(stringResource(R.string.li_copy_firsttime)) }
                    OutlinedButton(
                        onClick = onExistingAccount, modifier = Modifier.fillMaxWidth().heightIn(min = 54.dp), shape = buttonShape,
                        colors = ButtonDefaults.outlinedButtonColors(containerColor = PompColors.PaperRaised, contentColor = PompColors.Ink),
                        border = BorderStroke(1.dp, PompColors.Divider),
                    ) { Text(stringResource(R.string.li_copy_haveaccount)) }
                }
            }
        }
    }
}
