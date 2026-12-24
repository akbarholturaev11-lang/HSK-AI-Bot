package com.pomp.hskai.feature.limit

import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.ProColors
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.text.ResetTime
import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.data.api.ProOfferDto
import com.pomp.hskai.data.api.ProOfferReportDto
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet
import com.pomp.hskai.feature.subscription.AndroidLavaApi
import com.pomp.hskai.feature.subscription.CheckoutPrimary
import com.pomp.hskai.feature.subscription.ExitReply
import com.pomp.hskai.feature.subscription.LavaCheckoutRepository
import java.time.Instant
import java.time.ZoneId
import kotlinx.coroutines.launch

private enum class OfferStep { SHEET, WATCHING, LEAVING, PLANS }

/**
 * The server's Pro offer at a limit, the native twin of the web `hsk-pro-offer.js`.
 *
 * The server decides what is offered and to whom. This shows it, starts the
 * free Pro or plays the video that gives one lesson back, and returns the learner to the lesson; nothing here waits for a
 * request before it opens or closes. True once the plans are the next step;
 * until then the sheet, or nothing, stands here.
 */
@Composable
internal fun proOfferDecided(
    offer: ProOfferDto,
    sourceKey: String,
    limit: LimitGate,
    onClose: () -> Unit,
    onPractice: () -> Unit,
    onOpened: () -> Unit,
    onRestored: () -> Unit,
    onDiscount: (ExitReply) -> Unit,
): Boolean {
    val context = LocalContext.current
    val app = context.applicationContext as HskAiApplication
    var step by remember(sourceKey) { mutableStateOf(if (offer.isCurrent()) OfferStep.SHEET else OfferStep.PLANS) }
    var asked by remember(sourceKey) { mutableStateOf(false) }
    var shown by remember(sourceKey) { mutableStateOf(false) }
    var film by remember(sourceKey) { mutableStateOf(offer.video?.film()) }
    var filmFailed by remember(sourceKey) { mutableStateOf(false) }
    val close by rememberUpdatedState(onClose)
    val goOn by rememberUpdatedState(onOpened)
    val report: (String) -> Unit = { action ->
        app.applicationScope.launch {
            app.studyPreferencesRepository.reportProOffer(ProOfferReportDto(offer.door, offer.offer, action))
        }
    }

    val opened = stringResource(R.string.hsk_course_pro_offer_opened)
    val lessonBack = stringResource(R.string.hsk_course_pro_offer_watch_done)
    val until = proUntil(
        stringResource(R.string.hsk_course_pro_offer_until),
        stringResource(R.string.hsk_course_pro_offer_months),
        limit.state.accessUntil,
    )
    // A learner whose Trial lessons ran out already has access: only access that came on here counts.
    val hadAccess = remember(sourceKey) { limit.state.accessActive }
    LaunchedEffect(limit.state.accessActive) {
        if (hadAccess || !limit.state.accessActive) return@LaunchedEffect
        Toast.makeText(context, listOfNotNull(opened, until).joinToString("\n"), Toast.LENGTH_LONG).show()
        goOn()
    }

    when (step) {
        OfferStep.PLANS -> return true
        OfferStep.LEAVING -> LaunchedEffect(Unit) {
            // The discount belongs to leaving a limit. Asked quietly, over the page the learner came back to.
            val repository = LavaCheckoutRepository(app.nativeApi(AndroidLavaApi::class.java),
                app.authRepository::accessToken, app.authRepository::invalidateSession, sourceKey)
            val reply = (repository.exitOffer("view") as? ApiResult.Success)?.value
            if (reply != null && reply.ok && reply.available && reply.percent == 20) {
                onDiscount(reply)
                step = OfferStep.PLANS
            } else {
                close()
            }
        }
        OfferStep.WATCHING -> RestoreVideo(
            film = film ?: return false,
            repository = remember { LimitRestoreRepository(app.nativeApi(LimitRestoreApi::class.java),
                app.authRepository::accessToken, app.authRepository::invalidateSession) },
            onLeave = { step = OfferStep.SHEET },
            onBroken = { film = null; filmFailed = true; step = OfferStep.SHEET },
            onRestored = {
                Toast.makeText(context, lessonBack, Toast.LENGTH_LONG).show()
                limit.actions.onRecheck()
                onRestored()
            },
        )
        OfferStep.SHEET -> {
            LaunchedEffect(Unit) { if (!shown) { shown = true; report("shown") } }
            ProOfferSheet(
                offer = offer,
                busy = limit.state.trialStarting || (asked && limit.state.trialError.isEmpty()),
                failed = asked && !limit.state.trialStarting && limit.state.trialError.isNotEmpty(),
                onAccept = {
                    report("accept")
                    if (offer.isTrial) {
                        asked = true
                        limit.actions.onStartTrial(offer.door)
                    } else {
                        step = OfferStep.PLANS
                    }
                },
                onLater = {
                    when {
                        // The start was already sent: the server is asked again, nothing more is offered.
                        asked -> { limit.actions.onRecheck(); onClose() }
                        else -> {
                            report("later")
                            // The 20% offer belongs to a limit only.
                            if (offer.isTrial || offer.left > 0) onClose() else step = OfferStep.LEAVING
                        }
                    }
                },
                onPractice = onPractice,
                videoFailed = filmFailed,
                onWatch = { filmFailed = false; step = OfferStep.WATCHING }.takeIf { film != null },
            )
        }
    }
    return false
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun ProOfferSheet(
    offer: ProOfferDto,
    busy: Boolean,
    failed: Boolean,
    onAccept: () -> Unit,
    onLater: () -> Unit,
    onPractice: () -> Unit,
    videoFailed: Boolean = false,
    onWatch: (() -> Unit)? = null,
) {
    val tomorrow = offer.left == 0 && opensTomorrow(offer.opensAt)
    AssistantModalBottomSheet(
        onDismissRequest = onLater,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = ProColors.Paper,
        showAssistant = false,
    ) {
        Column(
            Modifier.align(Alignment.CenterHorizontally).widthIn(max = 480.dp).fillMaxWidth()
                .verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, bottom = 12.dp)
                .testTag("pro-offer-sheet"),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(if (offer.left > 0) stringResource(R.string.hsk_course_pro_offer_left).replace("{count}", offer.left.toString())
                else stringResource(R.string.hsk_course_pro_offer_title), color = ProColors.Ink, fontSize = 22.sp,
                lineHeight = 29.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center,
                modifier = Modifier.padding(horizontal = 8.dp).semantics { heading() })
            Row(Modifier.padding(top = 28.dp, bottom = 22.dp, start = if (offer.practice) 0.dp else 34.dp,
                end = if (offer.practice) 0.dp else 34.dp).fillMaxWidth().height(IntrinsicSize.Max),
                horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                OfferProCard(stringResource(if (offer.isTrial) R.string.hsk_course_pro_offer_free else R.string.hsk_course_pro_offer_get),
                    Modifier.weight(1f))
                if (offer.practice) OfferCard(stringResource(R.string.hsk_course_pro_offer_practice),
                    stringResource(R.string.hsk_course_pro_offer_free), Modifier.weight(1f), onPractice) { PracticeArt() }
                OfferCard(stringResource(R.string.hsk_course_pro_offer_lessons),
                    if (offer.left > 0) offer.left.toString()
                    else if (tomorrow) stringResource(R.string.hsk_course_pro_offer_tomorrow)
                    else ResetTime.localClock(offer.opensAt).orEmpty(), Modifier.weight(1f), null) { ClockArt() }
            }
            if (failed || videoFailed) {
                Text(stringResource(if (failed) R.string.hsk_course_trial_fail else R.string.hsk_course_pro_offer_watch_fail), color = ProColors.CtaDeep, fontSize = 14.sp,
                    fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, modifier = Modifier.padding(bottom = 12.dp))
            } else if (offer.isTrial) {
                Text(stringResource(R.string.hsk_course_pro_offer_fine), color = ProColors.Muted, fontSize = 14.sp,
                    textAlign = TextAlign.Center, modifier = Modifier.padding(bottom = 12.dp))
            }
            CheckoutPrimary(stringResource(if (offer.isTrial) R.string.hsk_course_pro_offer_start
                else R.string.hsk_course_pro_offer_buy).uppercase(), busy = busy,
                modifier = Modifier.testTag("pro-offer-go"), onClick = onAccept)
            if (onWatch != null) OutlinedButton(onClick = onWatch, enabled = !busy, shape = RoundedCornerShape(16.dp),
                border = BorderStroke(2.dp, ProColors.Line), modifier = Modifier.padding(top = 12.dp).fillMaxWidth()
                    .heightIn(min = 52.dp).testTag("pro-offer-watch"),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = ProColors.Surface, contentColor = PompColors.Blue)) {
                Icon(Icons.Default.PlayArrow, null, modifier = Modifier.padding(end = 6.dp).size(22.dp))
                Text(stringResource(R.string.hsk_course_pro_offer_watch), fontSize = 15.sp, fontWeight = FontWeight.ExtraBold,
                    textAlign = TextAlign.Center)
            }
            TextButton(onClick = onLater, modifier = Modifier.padding(top = 10.dp).fillMaxWidth().heightIn(min = 48.dp)
                .testTag("pro-offer-later")) {
                Text(stringResource(if (tomorrow) R.string.hsk_course_pro_offer_later_tomorrow
                    else R.string.hsk_course_pro_offer_later).uppercase(), color = ProColors.CtaDeep, fontSize = 15.sp,
                    fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center)
            }
        }
    }
}

private val GoldToRed = listOf(Color(0xFFE9A916), Color(0xFFE04A40))

@Composable
private fun OfferProCard(value: String, modifier: Modifier) {
    Box(modifier.fillMaxHeight()) {
        Column(
            Modifier.fillMaxWidth().fillMaxHeight().heightIn(min = 216.dp).clip(RoundedCornerShape(14.dp))
                .background(ProColors.Surface)
                .border(BorderStroke(3.dp, Brush.verticalGradient(GoldToRed)), RoundedCornerShape(14.dp))
                .semantics(mergeDescendants = true) {},
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text("PRO", color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.Black,
                fontStyle = FontStyle.Italic, textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().background(Brush.horizontalGradient(
                    listOf(Color(0xFFF6C945), Color(0xFFE9A916), Color(0xFFE04A40)))).padding(vertical = 4.dp))
            CardBody(stringResource(R.string.hsk_course_pro_offer_lesson), value, ProColors.CtaDeep) { CrownArt() }
        }
        Icon(Icons.Default.Check, null, tint = ProColors.OnCta, modifier = Modifier.align(Alignment.TopEnd)
            .offset(x = 9.dp, y = (-11).dp).size(27.dp).background(ProColors.Cta, CircleShape)
            .border(2.dp, ProColors.Paper, CircleShape).padding(5.dp))
    }
}

@Composable
private fun OfferCard(name: String, value: String, modifier: Modifier, onClick: (() -> Unit)?, art: @Composable () -> Unit) {
    val shape = RoundedCornerShape(14.dp)
    Column(
        modifier.fillMaxHeight().padding(top = 28.dp).heightIn(min = 188.dp).clip(shape).background(ProColors.Surface)
            .border(2.dp, ProColors.Line, shape)
            .then(if (onClick == null) Modifier else Modifier.clickable(role = Role.Button, onClick = onClick))
            .semantics(mergeDescendants = true) {},
        horizontalAlignment = Alignment.CenterHorizontally,
    ) { CardBody(name, value, PompColors.Blue, art) }
}

@Composable
private fun androidx.compose.foundation.layout.ColumnScope.CardBody(name: String, value: String, tint: Color,
    art: @Composable () -> Unit) {
    Box(Modifier.padding(top = 18.dp).size(56.dp, 48.dp), contentAlignment = Alignment.Center) { art() }
    Spacer(Modifier.weight(1f).heightIn(min = 10.dp))
    Text(name, color = ProColors.Ink, fontSize = 15.sp, lineHeight = 18.sp, fontWeight = FontWeight.ExtraBold,
        textAlign = TextAlign.Center, modifier = Modifier.padding(horizontal = 4.dp))
    Text(value.uppercase(), color = tint, fontSize = 12.sp, lineHeight = 15.sp, fontWeight = FontWeight.ExtraBold,
        textAlign = TextAlign.Center, modifier = Modifier.padding(start = 3.dp, end = 3.dp, top = 8.dp, bottom = 14.dp))
}

/** The web sheet's crown, in its 64 by 52 box. */
@Composable
private fun CrownArt() {
    val crown = remember { PathParser().parsePathString("M6 12l13 11L32 4l13 19 13-11-5 30H11z").toPath() }
    Canvas(Modifier.size(56.dp, 46.dp)) {
        scale(size.width / 64f, size.height / 52f, Offset.Zero) {
            drawPath(crown, Brush.linearGradient(listOf(Color(0xFFF6C945), Color(0xFFE9A916), Color(0xFFE04A40)),
                Offset(6f, 4f), Offset(58f, 42f)))
            drawPath(crown, Color(0xFFB9820A), style = Stroke(2f))
            drawRoundRect(Color(0xFFE04A40), Offset(11f, 44f), Size(42f, 7f), CornerRadius(3.5f))
        }
    }
}

@Composable
private fun PracticeArt() {
    Box(Modifier.size(56.dp, 46.dp), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(56.dp, 46.dp)) {
            scale(size.width / 60f, size.height / 48f, Offset.Zero) {
                rotate(-9f, Offset(23f, 26f)) {
                    drawRoundRect(Color(0xFFBFE5CF), Offset(6f, 9f), Size(34f, 34f), CornerRadius(7f))
                }
                drawRoundRect(Color(0xFF2FA06A), Offset(20f, 6f), Size(34f, 36f), CornerRadius(7f))
            }
        }
        Text("字", color = Color.White, fontSize = with(androidx.compose.ui.platform.LocalDensity.current) { 20.dp.toSp() },
            fontWeight = FontWeight.ExtraBold, modifier = Modifier.offset(x = 6.5.dp))
    }
}

@Composable
private fun ClockArt() {
    Canvas(Modifier.size(46.dp)) {
        scale(size.width / 48f, size.height / 48f, Offset.Zero) {
            val line = Color(0xFF2F6F9E)
            drawCircle(Color(0xFFD9E7F1), 20f, Offset(24f, 24f))
            drawCircle(line, 20f, Offset(24f, 24f), style = Stroke(4f))
            drawLine(line, Offset(24f, 13f), Offset(24f, 24f), 4f, StrokeCap.Round)
            drawLine(line, Offset(24f, 24f), Offset(32f, 29f), 4f, StrokeCap.Round)
        }
    }
}

/** Whether the lessons open on tomorrow's date where the learner lives; otherwise a clock time is shown. */
internal fun opensTomorrow(opensAt: String?, now: Instant = Instant.ofEpochMilli(AppClock.now()),
    zone: ZoneId = LearnerZone.current()): Boolean =
    ResetTime.instant(opensAt)?.atZone(zone)?.toLocalDate() == now.atZone(zone).toLocalDate().plusDays(1)

/** «{day}-{month}gacha sizniki» with the learner's own date, or null when the server named no end. */
internal fun proUntil(template: String, months: String, until: String?, zone: ZoneId = LearnerZone.current()): String? {
    val date = ResetTime.instant(until)?.atZone(zone)?.toLocalDate() ?: return null
    val month = months.split("|").getOrNull(date.monthValue - 1) ?: return null
    return template.replace("{day}", date.dayOfMonth.toString()).replace("{month}", month)
}
