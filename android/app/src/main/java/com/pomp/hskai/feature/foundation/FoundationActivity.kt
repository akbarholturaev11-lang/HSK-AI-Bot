package com.pomp.hskai.feature.foundation

import androidx.core.content.ContextCompat
import androidx.compose.ui.platform.LocalContext
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose.rememberLauncherForActivityResult
import android.content.pm.PackageManager
import android.content.Context
import android.Manifest
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.MainActivity
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.auth.AuthState
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter

/** Full-screen native Starter 0 flow. Not exported; only the course map can open it. */
class FoundationActivity : ComponentActivity() {

    // Foundation runs in its own activity, so it must apply the same account
    // locale as MainActivity before Android resolves string resources.
    override fun attachBaseContext(newBase: Context) {
        super.attachBaseContext(AppLocale.wrap(newBase))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as HskAiApplication
        setContent {
            PompHskAiTheme {
                com.pomp.hskai.feature.assistant.AssistantHost(app, { uri ->
                    startActivity(Intent(this, MainActivity::class.java).setData(android.net.Uri.parse(uri)))
                    finish()
                }) {
                  CompositionLocalProvider(LocalCardShell provides intent.getBooleanExtra(EXTRA_CARD_SHELL, false)) {
                  FoundationActivityContent(
                    app = app,
                    onClose = ::finish,
                    onCompleted = ::returnToFreshCourse,
                )
                }
                }
            }
        }
    }

    companion object {
        private const val EXTRA_CARD_SHELL = "card_shell"

        /** The course map decides the card look; this screen has no map of its own. */
        fun intent(context: android.content.Context, cardShell: Boolean): Intent =
            Intent(context, FoundationActivity::class.java).putExtra(EXTRA_CARD_SHELL, cardShell)
    }

    private fun returnToFreshCourse() {
        startActivity(
            Intent(this, MainActivity::class.java)
                .putExtra("hsk_feedback_context", "foundation")
                .setData(
                    android.net.Uri.parse(
                        DeepLinkRouter.uriFor(AppDestination.CurrentLesson)
                    )
                )
                .addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK,
                )
        )
        finish()
    }
}

@Composable
private fun FoundationActivityContent(
    app: HskAiApplication,
    onClose: () -> Unit,
    onCompleted: () -> Unit,
) {
    val auth by app.authRepository.state.collectAsStateWithLifecycle()

    // The app may be offline when this opens; only this screen's own check
    // decides whether the server is back, not the state it inherited.
    var checked by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        app.authRepository.bootstrap()
        checked = true
    }

    LaunchedEffect(auth, checked) {
        if (
            auth is AuthState.Unauthenticated ||
            auth is AuthState.BootstrapFailed ||
            (checked && auth is AuthState.Offline)
        ) {
            onClose()
        }
    }

    when (val current = auth) {
        is AuthState.Authenticated -> {
            val model: FoundationViewModel = viewModel(
                factory = FoundationViewModel.Factory(
                    repository = app.courseRepository,
                    featureRepository = app.featureRepository,
                    recorder = app.voiceRecorder,
                    audioPlayer = app.lessonAudioPlayer,
                    language = current.account.language,
                )
            )
            val state by model.state.collectAsStateWithLifecycle()
            LaunchedEffect(state.completed) {
                if (state.completed) onCompleted()
            }
            // The speaking step cannot record before the learner allows it.
            val context = LocalContext.current
            val micPermission = rememberLauncherForActivityResult(
                ActivityResultContracts.RequestPermission(),
            ) { granted ->
                if (granted) model.checkPronunciation()
            }
            FoundationScreen(
                state = state,
                onChoose = model::choose,
                onAddBuilderToken = model::addBuilderToken,
                onUndoBuilderToken = model::undoBuilderToken,
                onSubmitBuilder = model::submitBuilder,
                onCheckPronunciation = {
                    val granted = ContextCompat.checkSelfPermission(
                        context,
                        Manifest.permission.RECORD_AUDIO,
                    ) == PackageManager.PERMISSION_GRANTED
                    if (granted) {
                        model.checkPronunciation()
                    } else {
                        micPermission.launch(Manifest.permission.RECORD_AUDIO)
                    }
                },
                onSkipSpeaking = model::skipSpeaking,
                onPlayAudio = model::playAudio,
                onPlayText = model::playText,
                onAdvance = model::advance,
                onRetry = {
                    if (state.cards.isEmpty()) model.load() else model.retrySave()
                },
                onClose = onClose,
            )
        }
        else -> Surface(Modifier.fillMaxSize(), color = PompColors.Paper) {
            Box(contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = PompColors.Cinnabar)
            }
        }
    }
}
