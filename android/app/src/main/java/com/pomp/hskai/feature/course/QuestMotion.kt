package com.pomp.hskai.feature.course

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.EaseIn
import androidx.compose.animation.core.EaseInOut
import androidx.compose.animation.core.EaseOut
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import com.pomp.hskai.core.design.components.HskKey
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.hskTrack
import kotlin.math.cos
import kotlin.math.sin

/*
 * How a chest opens: the keyframes of the web module (`course-quests.css` and
 * `course-quests.js`), millisecond for millisecond. The rhythm is the owner's
 * reference: the chest knocks, a breath of silence with the lid pressed down,
 * the lid flies up, the coins leave it one after another and the number climbs
 * with them. Times are counted from the moment the lid opens or the badge falls.
 */
internal object QuestMotion {
    const val KNOCK_MILLIS = 850L
    const val HOLD_MILLIS = 50L
    const val KNOCK_LOOP_MILLIS = 200
    const val COIN_MILLIS = 320
    const val COIN_GAP_MILLIS = 70
    const val STAMP_MILLIS = 170
    const val ICE_AFTER_COINS_MILLIS = 420
    /** Everything has come to rest. */
    const val LENGTH_MILLIS = 1_400

    /** Five coins for a small prize, nine for a big one. */
    fun coins(xp: Int): Int = if (xp > 5) 9 else if (xp > 0) 5 else 0

    fun coinSound(xp: Int): HskMoment = if (coins(xp) > 5) HskMoment.TREASURE else HskMoment.COINS

    /** What the number says [at] ms: it climbs with every coin that reaches it. */
    fun counted(xp: Int, at: Float): Int {
        val coins = coins(xp)
        if (coins == 0 || at < COIN_MILLIS) return 0
        val landed = (((at - COIN_MILLIS) / COIN_GAP_MILLIS).toInt() + 1).coerceAtMost(coins)
        return Math.round(xp * landed / coins.toFloat())
    }

    private val Spring = CubicBezierEasing(.25f, .8f, .35f, 1f)
    private val LidX = arrayOf(HskKey(0f, 1.08f, EaseOut), HskKey(.3f, .9f, EaseOut), HskKey(.62f, 1.04f, EaseOut), HskKey(1f, 1f))
    private val LidY = arrayOf(HskKey(0f, .88f, EaseOut), HskKey(.3f, 1.12f, EaseOut), HskKey(.62f, .97f, EaseOut), HskKey(1f, 1f))
    private val Joy = arrayOf(HskKey(0f, 40f, Spring), HskKey(.42f, -14f, Spring), HskKey(.72f, 4f, Spring), HskKey(1f, 0f))
    private val Stamp = arrayOf(HskKey(0f, 2.5f, EaseIn), HskKey(.4f, .9f, EaseIn), HskKey(.7f, 1.06f, EaseIn), HskKey(1f, 1f))
    private val StampShown = arrayOf(HskKey(0f, 0f, EaseIn), HskKey(.4f, 1f))
    private val Pop = arrayOf(HskKey(0f, .6f, EaseOut), HskKey(.7f, 1.08f, EaseOut), HskKey(1f, 1f))

    fun lidX(at: Float) = hskTrack(LidX, at / 340f)
    fun lidY(at: Float) = hskTrack(LidY, at / 340f)
    /** In the units of the picture. */
    fun joyY(at: Float) = hskTrack(Joy, at / 520f)
    fun stamp(at: Float) = hskTrack(Stamp, at / 420f)
    fun stampShown(at: Float) = hskTrack(StampShown, at / 420f)
    fun word(at: Float) = hskTrack(Pop, (at - 300f) / 350f)
    fun wordShown(at: Float) = if (at < 300f) 0f else ((at - 300f) / 140f).coerceAtMost(1f)
}

private val StarShape = Path().apply {
    // A star of four points in a box of two units around the middle.
    val points = listOf(0f to -1f, .22f to -.22f, 1f to 0f, .22f to .22f, 0f to 1f, -.22f to .22f, -1f to 0f, -.22f to -.22f)
    points.forEachIndexed { index, (x, y) -> if (index == 0) moveTo(x, y) else lineTo(x, y) }
    close()
}

/** Never over the Panda's face: from 52 degrees to the right of up, all the way round below. */
private fun starTurn(index: Int) = Math.toRadians(52.0 + index * 23.0)
private fun starFar(index: Int) = 38f + (index * 7) % 16

private val BurstEase = CubicBezierEasing(.15f, .7f, .3f, 1f)
private val BurstReach = arrayOf(HskKey(0f, 0f, BurstEase), HskKey(.3f, 14f, BurstEase), HskKey(1f, 21f))
private val BurstScale = arrayOf(HskKey(0f, 0f, BurstEase), HskKey(.3f, 1.5f, BurstEase), HskKey(1f, 0f))
private val DriftShown = arrayOf(HskKey(0f, 0f), HskKey(.35f, .95f), HskKey(.7f, .75f), HskKey(1f, 0f))
private val CoinEase = CubicBezierEasing(.3f, .6f, .5f, 1f)
private val CoinX = arrayOf(HskKey(0f, 0f, CoinEase), HskKey(.55f, 9f, CoinEase), HskKey(1f, 0f))
private val CoinY = arrayOf(HskKey(0f, 0f, CoinEase), HskKey(.55f, -5.6f, CoinEase), HskKey(1f, -7.6f))
private val CoinScale = arrayOf(HskKey(0f, .4f, CoinEase), HskKey(.55f, 1.15f, CoinEase), HskKey(1f, .5f))
private val CoinShown = arrayOf(HskKey(0f, 1f), HskKey(.88f, 1f), HskKey(1f, 0f))

private fun DrawScope.star(index: Int, reach: Float, scale: Float, alpha: Float) {
    if (scale <= 0f || alpha <= 0f) return
    val star = size.height * 11f / 390f
    val far = starFar(index) / 100f * reach * star * 2f
    val turn = starTurn(index)
    translate(size.width / 2f + sin(turn).toFloat() * far, size.height * .6f - cos(turn).toFloat() * far) {
        scale(star * scale, Offset.Zero) { drawPath(StarShape, Color.White, alpha = alpha) }
    }
}

/** Stars that drift around the closed chest, or their burst, the ring of light and the flying coins at [at] ms. */
@Composable
internal fun QuestSparkle(stage: QuestStage, coins: Int, at: () -> Float, modifier: Modifier) {
    val measurer = rememberTextMeasurer()
    val drift by rememberInfiniteTransition(label = "quest-stars")
        .animateFloat(0f, 1f, infiniteRepeatable(tween(1_800, easing = LinearEasing)), label = "quest-stars-drift")
    Canvas(modifier) {
        if (stage == QuestStage.CLOSED) {
            for (index in 0 until 12) {
                val part = (drift + index * .228f) % 1f
                star(index, 9f + 8f * EaseOut.transform(part), part, hskTrack(DriftShown, part))
            }
            return@Canvas
        }
        val now = at() - if (stage == QuestStage.BADGE) QuestMotion.STAMP_MILLIS else 0
        if (now < 0f) return@Canvas
        val ring = (now / 500f)
        if (ring < 1f) {
            val part = EaseOut.transform(ring)
            val radius = size.height * .23f * (.2f + 2.3f * part)
            val centre = Offset(size.width / 2f, size.height * .6f)
            drawCircle(
                Brush.radialGradient(
                    .55f to Color.Transparent, .8f to Color.White.copy(alpha = .8f * (1f - part)), 1f to Color.Transparent,
                    center = centre, radius = radius,
                ),
                radius, centre,
            )
        }
        val burst = now / 700f
        if (burst < 1f) for (index in 0 until 12) star(index, hskTrack(BurstReach, burst), hskTrack(BurstScale, burst), 1f)
        for (index in 0 until coins) coinInFlight(measurer, index, (now - index * QuestMotion.COIN_GAP_MILLIS) / 360f)
    }
}

private fun DrawScope.coinInFlight(measurer: TextMeasurer, index: Int, part: Float) {
    if (part !in 0f..1f) return
    val coin = size.height * .11f
    val aside = (if (index % 2 == 1) 1 else -1) * (6 + index * 5 % 14) / 100f
    val x = size.width / 2f + aside * hskTrack(CoinX, part) * coin
    val y = size.height * .6f + hskTrack(CoinY, part) * coin
    questCoin(measurer, x, y, coin / 2f * .9f * hskTrack(CoinScale, part), hskTrack(CoinShown, part))
}

/** The closed chest: it rocks, then harder, and stands still with the lid pressed down just before it opens. */
@Composable
internal fun questKnocking(): () -> Float {
    val transition = rememberInfiniteTransition(label = "quest-knock")
    val part = transition.animateFloat(0f, 1f, infiniteRepeatable(tween(400, easing = LinearEasing)), label = "quest-knock-part")
    return { part.value }
}

private val Rock = arrayOf(HskKey(0f, 0f, EaseInOut), HskKey(.25f, -1f, EaseInOut), HskKey(.75f, 1f, EaseInOut), HskKey(1f, 0f))

/** Degrees at [part] of 400 ms: one slow rock first, then two hard ones in the same time. */
internal fun questRock(part: Float, hard: Boolean): Float =
    if (hard) 4f * hskTrack(Rock, part * 2f % 1f) else 2.5f * hskTrack(Rock, part)

/** What the learner has already watched move in this session; the view model keeps it between the screens. */
class QuestsSeen {
    private val bars = mutableMapOf<String, Pair<String, Float>>()
    private var chest: String? = null
    var opened: Pair<String, Int>? = null

    /** True once for a chest that was not there when the learner last saw the plan. */
    fun lands(waiting: String): Boolean {
        val before = chest
        chest = waiting
        return waiting.isNotEmpty() && before != null && before != waiting
    }

    /** Where the [bar] of this month or week starts from, and remembers where it is [now]. */
    fun from(bar: String, of: String, now: Float): Float {
        val before = bars.put(bar, of to now)
        return if (before?.first == of) before.second else 0f
    }
}

/** One bar on its way: [wait] ms after the page opened, for [GROW_MILLIS]; then it knocks on what stands at its end. */
internal class QuestGrowth(val from: Float, val to: Float, val wait: Int) {
    val moves get() = to > from

    fun fraction(at: Float): Float =
        if (!moves) to else from + (to - from) * GrowEase.transform(((at - wait) / GROW_MILLIS).coerceIn(0f, 1f))

    fun knock(at: Float): Float = if (!moves) 1f else hskTrack(Knock, (at - wait - 430f) / 400f)

    companion object {
        const val GROW_MILLIS = 450f
        const val NEXT_MILLIS = 560
        private val GrowEase = CubicBezierEasing(.5f, .05f, .7f, .7f)
        private val Knock = arrayOf(HskKey(0f, 1f, EaseOut), HskKey(.35f, 1.18f, EaseOut), HskKey(.65f, .96f, EaseOut), HskKey(1f, 1f))
    }
}

private val LandEase = CubicBezierEasing(.2f, .8f, .3f, 1f)
private val LandY = arrayOf(HskKey(0f, -26f, LandEase), HskKey(.45f, 3f, LandEase), HskKey(.7f, 0f))
private val LandX = arrayOf(HskKey(0f, .3f, LandEase), HskKey(.45f, 1.14f, LandEase), HskKey(.7f, .95f, LandEase), HskKey(1f, 1f))
private val LandTall = arrayOf(HskKey(0f, .3f, LandEase), HskKey(.45f, .86f, LandEase), HskKey(.7f, 1.06f, LandEase), HskKey(1f, 1f))

/** Drops the chest onto its step, [part] of the way (`qsArrive` on the web). */
internal fun Modifier.questLanding(part: () -> Float): Modifier = graphicsLayer {
    translationY = hskTrack(LandY, part()).dp.toPx()
    scaleX = hskTrack(LandX, part())
    scaleY = hskTrack(LandTall, part())
    alpha = (part() / .3f).coerceIn(0f, 1f)
}
