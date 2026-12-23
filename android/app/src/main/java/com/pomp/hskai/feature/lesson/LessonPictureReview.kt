package com.pomp.hskai.feature.lesson

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.StartOffset
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.ui.res.vectorResource
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import androidx.core.content.ContextCompat
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.PictureReviewCard
import com.pomp.hskai.domain.model.PictureWord

/*
 * UIUX-008 picture pronunciation deck, the Android twin of the Mini App's
 * `cardPictureReview`: a stacked queue (the cards behind peek out a little
 * higher), a picture on the front, the lesson's microphone below and the
 * Mini App's quiet Skip under it. The answer is composed only after a scored
 * try; the card turns over (through 160°, settling flat to stay readable).
 */

private val CardShape = RoundedCornerShape(24.dp)
private const val PEEK_DP = 15f
private const val DEPTH_SCALE = 0.07f
private const val VISIBLE_DEPTH = 3

@Composable
fun PictureReviewDeckView(
    card: PictureReviewCard,
    deck: PictureDeckState,
    pinyin: PinyinVisibility,
    onSpeak: () -> Unit,
    onSkip: () -> Unit,
    onContinue: () -> Unit,
    /** The room the lesson leaves for the card; the controls sit at its bottom. */
    minHeight: Dp = PICTURE_DECK_MIN_HEIGHT,
    showControls: Boolean = true,
) {
    val context = LocalContext.current
    val motion = remember { !hskMotionOff(context) }
    // The Mini App's `.lesson-pron`: the stack is centred in the space that
    // is left and the microphone, hint and Skip are pinned to the bottom.
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier.fillMaxWidth().heightIn(min = if (showControls) maxOf(minHeight, PICTURE_DECK_MIN_HEIGHT) else 0.dp),
    ) {
        Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            PictureStack(card = card, deck = deck, pinyin = pinyin, motion = motion, onContinue = onContinue)
        }
        if (showControls) PictureReviewControls(deck, onSpeak, onSkip, onContinue)
    }
}

/** The deck's real actions, shared by standalone previews and the pinned lesson footer. */
@Composable
internal fun PictureReviewControls(deck: PictureDeckState, onSpeak: () -> Unit, onSkip: () -> Unit, onContinue: () -> Unit) {
    val context = LocalContext.current
    val motion = remember { !hskMotionOff(context) }
    var permissionDenied by remember { mutableStateOf(false) }
    val phase = deck.phase
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        Spacer(Modifier.height(PompSpacing.Small))
        val revealed = phase is PicturePhase.Reveal || phase is PicturePhase.Leaving
        Box(modifier = Modifier.fillMaxWidth().heightIn(min = 84.dp), contentAlignment = Alignment.Center) {
            if (revealed) {
                LessonActionButton(
                    text = stringResource(R.string.hsk_common_action_continue),
                    onClick = onContinue,
                    enabled = phase is PicturePhase.Reveal,
                )
            } else {
                PictureMicButton(
                    enabled = phase == PicturePhase.Ask,
                    isRecording = phase == PicturePhase.Recording,
                    motion = motion,
                    onSpeak = onSpeak,
                    onPermissionResult = { denied -> permissionDenied = denied },
                )
            }
        }
        Spacer(Modifier.height(PompSpacing.Small))
        val error = deck.error
        val status = when {
            phase == PicturePhase.Recording -> stringResource(R.string.foundation_speak_listening)
            phase == PicturePhase.Scoring -> stringResource(R.string.foundation_speak_checking)
            phase is PicturePhase.Reveal ->
                stringResource(if (phase.passed) R.string.hsk_course_correct else R.string.hsk_course_wrong)
            error != null -> stringResource(error.messageRes)
            deck.unclear -> stringResource(R.string.hsk_course_pronunciation_bad)
            else -> stringResource(R.string.hsk_course_pronunciation_hint)
        }
        val statusColor = when {
            phase is PicturePhase.Reveal -> if (phase.passed) PompColors.JadeInk else PompColors.GoldInk
            error != null -> PompColors.FlameInk
            deck.unclear -> PompColors.InkSecondary
            else -> PompColors.InkSecondary
        }
        Text(
            text = status,
            style = MaterialTheme.typography.bodySmall.copy(fontSize = 14.sp),
            color = statusColor,
            textAlign = TextAlign.Center,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
        )
        if (permissionDenied) {
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = stringResource(R.string.lesson_microphone_permission_required),
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.FlameInk,
                textAlign = TextAlign.Center,
            )
        }
        Spacer(Modifier.height(PompSpacing.XSmall))
        PictureSkipButton(enabled = phase !is PicturePhase.Leaving, onClick = onSkip)
    }
}

/** The Mini App's `.lesson-pron { min-height: 460px }`. */
private val PICTURE_DECK_MIN_HEIGHT = 460.dp

/** The Mini App's `.pr-skip`: quiet text and a skip icon, no button chrome. */
@Composable
private fun PictureSkipButton(enabled: Boolean, onClick: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.XSmall),
        modifier = Modifier
            .heightIn(min = 48.dp)
            .clip(RoundedCornerShape(10.dp))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Small),
    ) {
        Text(
            text = stringResource(R.string.hsk_course_pronunciation_skip),
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
            color = PompColors.InkSecondary,
        )
        Icon(
            imageVector = ImageVector.vectorResource(R.drawable.ic_phosphor_skip_forward),
            contentDescription = null,
            tint = PompColors.InkSecondary,
            modifier = Modifier.size(16.dp),
        )
    }
}

@Composable
private fun PictureStack(
    card: PictureReviewCard,
    deck: PictureDeckState,
    pinyin: PinyinVisibility,
    motion: Boolean,
    onContinue: () -> Unit,
) {
    // A short 3D deal when the deck first appears.
    val intro = remember(card.materialRef) { Animatable(if (motion) 0f else 1f) }
    LaunchedEffect(card.materialRef) {
        if (motion) intro.animateTo(1f, tween(durationMillis = 560, easing = LinearEasing))
    }
    BoxWithConstraints(
        modifier = Modifier.fillMaxWidth().padding(top = PompSpacing.XXLarge, bottom = PompSpacing.Large),
        contentAlignment = Alignment.TopCenter,
    ) {
        val width = if (maxWidth < 280.dp) maxWidth else 280.dp
        val density = LocalDensity.current
        val measurer = rememberTextMeasurer()
        val textWidth = with(density) { (width - PompSpacing.XXLarge).roundToPx() }
        // Reserve the complete reveal from the first frame, including 200% type.
        // Measurement does not compose hidden answers into the accessibility tree.
        val bodyStyle = MaterialTheme.typography.bodyLarge
        val revealHeight = remember(card.words, textWidth, pinyin, measurer, bodyStyle) {
            card.words.maxOfOrNull { word ->
                fun height(text: String, style: androidx.compose.ui.text.TextStyle) =
                    measurer.measure(AnnotatedString(text), style, constraints = Constraints(maxWidth = textWidth)).size.height
                height(word.hanzi, PompTextStyles.hanziLarge) +
                    (if (pinyin == PinyinVisibility.ALL) height(word.pinyin, PompTextStyles.pinyin) else 0) +
                    height(word.meaning, bodyStyle)
            } ?: 0
        }
        val cardHeight = maxOf(250.dp, with(density) { revealHeight.toDp() } + PompSpacing.XXLarge + PompSpacing.Large)
        Box(modifier = Modifier.size(width = width, height = cardHeight)) {
            deck.order.take(VISIBLE_DEPTH).forEachIndexed { depth, wordIndex ->
                val word = card.words.getOrNull(wordIndex) ?: return@forEachIndexed
                key(wordIndex) {
                    PictureStackCard(
                        word = word,
                        depth = depth,
                        phase = if (depth == 0) deck.phase else PicturePhase.Ask,
                        pinyin = pinyin,
                        motion = motion,
                        introProgress = intro.value,
                        onContinue = onContinue,
                        modifier = Modifier.zIndex((VISIBLE_DEPTH - depth).toFloat()),
                    )
                }
            }
        }
    }
}

@Composable
private fun PictureStackCard(
    word: PictureWord,
    depth: Int,
    phase: PicturePhase,
    pinyin: PinyinVisibility,
    motion: Boolean,
    introProgress: Float,
    onContinue: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val density = LocalDensity.current
    val leaving = (phase as? PicturePhase.Leaving)?.outcome
    val passed: Boolean? = (phase as? PicturePhase.Reveal)?.passed ?: when (leaving) {
        PictureOutcome.PASS -> true
        PictureOutcome.WRONG -> false
        else -> null
    }
    val revealed = phase is PicturePhase.Reveal ||
        leaving == PictureOutcome.PASS || leaving == PictureOutcome.WRONG

    fun move(duration: Int) = if (motion) tween<Float>(duration, easing = FastOutSlowInEasing) else snap()
    val y by animateFloatAsState(
        targetValue = if (leaving == PictureOutcome.WRONG) 46f else -PEEK_DP * depth,
        animationSpec = move(320), label = "picture-y",
    )
    val x by animateFloatAsState(
        targetValue = when (leaving) {
            PictureOutcome.PASS -> 1.18f
            PictureOutcome.SKIP -> -1.18f
            else -> 0f
        },
        animationSpec = move(320), label = "picture-x",
    )
    val tilt by animateFloatAsState(
        targetValue = when (leaving) {
            PictureOutcome.PASS -> 9f
            PictureOutcome.SKIP -> -7f
            else -> 0f
        },
        animationSpec = move(320), label = "picture-tilt",
    )
    val scale by animateFloatAsState(
        targetValue = if (leaving == PictureOutcome.WRONG) 0.9f else 1f - DEPTH_SCALE * depth,
        animationSpec = move(320), label = "picture-scale",
    )
    val fade by animateFloatAsState(
        targetValue = if (leaving != null) 0f else 1f,
        animationSpec = move(320), label = "picture-fade",
    )
    // Turns through 160° and settles flat so the hanzi stays readable.
    val flip by animateFloatAsState(
        targetValue = if (revealed) 180f else 0f,
        animationSpec = if (revealed && motion) {
            keyframes {
                durationMillis = 520
                0f at 0
                160f at 370 using FastOutSlowInEasing
                180f at 520
            }
        } else {
            snap()
        },
        label = "picture-flip",
    )
    val fill by animateColorAsState(
        targetValue = when (passed) {
            true -> PompColors.JadeSoft
            false -> PompColors.GoldSoft
            null -> PompColors.CardSurface
        },
        label = "picture-fill",
    )
    val edge by animateColorAsState(
        targetValue = when (passed) {
            true -> PompColors.Jade
            false -> PompColors.Gold
            null -> PompColors.Divider
        },
        label = "picture-edge",
    )
    // The jump that announces a verdict.
    val hop = remember { Animatable(0f) }
    LaunchedEffect(phase is PicturePhase.Reveal) {
        if (phase is PicturePhase.Reveal && motion) {
            hop.animateTo(-14f, tween(durationMillis = 110, easing = FastOutSlowInEasing))
            hop.animateTo(0f, spring(dampingRatio = 0.45f, stiffness = 900f))
        }
    }
    val local = ((introProgress * 560f - depth * 70f) / 420f).coerceIn(0f, 1f)
    val dealt = FastOutSlowInEasing.transform(local)

    Box(
        modifier = modifier
            .fillMaxSize()
            .graphicsLayer {
                transformOrigin = TransformOrigin(0.5f, 0f)
                translationX = x * size.width
                translationY = (y + hop.value + (1f - dealt) * -70f) * density.density
                rotationZ = tilt
                rotationX = (1f - dealt) * 58f
                scaleX = scale
                scaleY = scale
                alpha = fade * dealt
                cameraDistance = 14f * density.density
            }
            .clickable(
                enabled = depth == 0 && phase is PicturePhase.Reveal,
                role = Role.Button,
                onClickLabel = stringResource(R.string.hsk_common_action_continue),
                onClick = onContinue,
            ),
    ) {
        // The Mini App's `0 6px 0 var(--shadow)` depth.
        Box(
            modifier = Modifier
                .matchParentSize()
                .offset(y = 6.dp)
                .clip(CardShape)
                .background(PompColors.Shadow),
        )
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .matchParentSize()
                .graphicsLayer {
                    rotationY = flip
                    cameraDistance = 14f * density.density
                }
                .clip(CardShape)
                .background(fill)
                .border(1.5.dp, edge, CardShape)
                .padding(PompSpacing.Large),
        ) {
            if (flip <= 90f) {
                // Only the front card shows its picture; the ones behind wait blank.
                if (depth == 0) {
                    Text(
                        text = word.image,
                        fontSize = 96.sp,
                        lineHeight = 120.sp,
                        // The picture's meaning is the question stimulus, not
                        // the hidden Chinese pronunciation being assessed.
                        modifier = Modifier.semantics { contentDescription = word.meaning },
                    )
                }
            } else {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                    modifier = Modifier.graphicsLayer { rotationY = 180f },
                ) {
                    Text(
                        text = word.hanzi,
                        style = PompTextStyles.hanziLarge,
                        color = PompColors.Ink,
                        textAlign = TextAlign.Center,
                    )
                    if (pinyin == PinyinVisibility.ALL && word.pinyin.isNotBlank()) {
                        Text(
                            text = word.pinyin,
                            style = PompTextStyles.pinyin,
                            color = PompColors.CinnabarInk,
                        )
                    }
                    if (word.meaning.isNotBlank()) {
                        Text(
                            text = word.meaning,
                            style = MaterialTheme.typography.bodyLarge,
                            color = PompColors.InkSecondary,
                            textAlign = TextAlign.Center,
                        )
                    }
                }
            }
        }
    }
}

/**
 * The Mini App's `.pr-mic`: a flat 78 dp round button on an 84 dp slot, with
 * two rings that ripple outwards while it listens (still when motion is off).
 */
@Composable
private fun PictureMicButton(
    enabled: Boolean,
    isRecording: Boolean,
    motion: Boolean,
    onSpeak: () -> Unit,
    onPermissionResult: (denied: Boolean) -> Unit,
) {
    // One microphone for the whole shared shell: the pronunciation card's.
    if (LocalCardShell.current) {
        LessonMicButton(enabled, isRecording, onSpeak, onPermissionResult)
        return
    }
    val context = LocalContext.current
    val permission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        onPermissionResult(!granted)
        if (granted) onSpeak()
    }
    Box(modifier = Modifier.size(84.dp), contentAlignment = Alignment.Center) {
        if (isRecording && motion) {
            val transition = rememberInfiniteTransition(label = "picture-mic-rings")
            for (offset in listOf(0, 700)) {
                val t by transition.animateFloat(
                    initialValue = 0f,
                    targetValue = 1f,
                    animationSpec = infiniteRepeatable(
                        animation = tween(durationMillis = 1_400, easing = FastOutSlowInEasing),
                        repeatMode = RepeatMode.Restart,
                        initialStartOffset = StartOffset(offset),
                    ),
                    label = "picture-mic-ring",
                )
                Box(
                    modifier = Modifier
                        .size(78.dp)
                        .graphicsLayer {
                            val grow = 1f + 0.7f * t
                            scaleX = grow
                            scaleY = grow
                            alpha = 0.6f * (1f - t)
                        }
                        .border(3.dp, PompColors.Cinnabar, CircleShape),
                )
            }
        }
        Surface(
            onClick = {
                val granted = ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.RECORD_AUDIO,
                ) == PackageManager.PERMISSION_GRANTED
                if (granted) {
                    onPermissionResult(false)
                    onSpeak()
                } else {
                    permission.launch(Manifest.permission.RECORD_AUDIO)
                }
            },
            enabled = enabled,
            shape = CircleShape,
            color = PompColors.Cinnabar,
            modifier = Modifier.size(78.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = ImageVector.vectorResource(R.drawable.ic_phosphor_microphone),
                    contentDescription = stringResource(R.string.hsk_course_course_voice_inline_a11y_mic),
                    tint = PompColors.Paper,
                    modifier = Modifier.size(31.dp),
                )
            }
        }
    }
}

/**
 * The lesson's microphone: the pronunciation card's wide cinnabar button, with
 * its permission request. Shared so the deck and the card cannot drift apart.
 */
@Composable
internal fun LessonMicButton(
    enabled: Boolean,
    isRecording: Boolean,
    onSpeak: () -> Unit,
    onPermissionResult: (denied: Boolean) -> Unit,
) {
    val context = LocalContext.current
    val permission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        onPermissionResult(!granted)
        if (granted) onSpeak()
    }
    val shell = LocalCardShell.current
    val micShape = RoundedCornerShape(20.dp)
    val micColor = if (shell) (if (isRecording) PompColors.Cinnabar else PompColors.Blue) else if (isRecording) PompColors.CinnabarInk else PompColors.Cinnabar
    Box(modifier = Modifier.padding(bottom = PompSpacing.Small)) {
        if (shell) Box(Modifier.matchParentSize().offset(y = 6.dp).clip(micShape).background(if (isRecording) PompColors.CinnabarInk else ShellBlueEdge))
        Surface(
            onClick = {
                val granted = ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.RECORD_AUDIO,
                ) == PackageManager.PERMISSION_GRANTED
                if (granted) {
                    onPermissionResult(false)
                    onSpeak()
                } else {
                    permission.launch(Manifest.permission.RECORD_AUDIO)
                }
            },
            enabled = enabled,
            shape = micShape,
            color = micColor,
            modifier = Modifier.size(width = 208.dp, height = 80.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = ImageVector.vectorResource(R.drawable.ic_phosphor_microphone),
                    contentDescription = stringResource(R.string.hsk_course_course_voice_inline_a11y_mic),
                    tint = if (shell) Color.White else if (isRecording) PompColors.Paper else PompColors.OnCinnabar,
                    modifier = Modifier.size(36.dp),
                )
            }
        }
    }
}
