package com.pomp.hskai.core.design.components

import androidx.compose.animation.core.CubicBezierEasing

/**
 * Compose adapter for the lesson beats of hsk-character-motion.js. One clock
 * per cue. Positions are in the canonical 100 × 110 character coordinate space;
 * the animation never has to know the device's density or layout.
 */
internal enum class PandaGesture(val durationMs: Int) {
    Still(0),
    LookLeft(2300), LookRight(2300), Listen(2300), Think(2300),
    Nod(523), Hop(550), EncourageLeft(745), EncourageRight(745), Streak(680),
}

internal data class PandaPose(
    val breath: Float = 0f,
    val gazeX: Float = 0f,
    val gazeY: Float = 0f,
    val lid: Float = 1f,
    val tilt: Float = 0f,
    val headY: Float = 0f,
    val earTilt: Float = 0f,
    val earY: Float = 0f,
    val leftArm: Float = 0f,
    val rightArm: Float = 0f,
    val feet: Float = 0f,
    val bodyY: Float = 0f,
    val width: Float = 1f,
    val height: Float = 1f,
    val shadow: Float = 1f,
)

private val rest = PandaPose()
private val ease = CubicBezierEasing(.32f, .06f, .27f, 1f)
private fun track(vararg values: Float) = Array(values.size) { i ->
    HskKey(i.toFloat() / values.lastIndex, values[i], ease)
}

// The Web Animations keyframes are equally spaced. Construct tracks once,
// not for every draw. Positive arm angles rotate clockwise on the canvas.
private val pulse = track(0f, 1f, 0f)
private val nod = track(0f, 1f, 0f, 0f)
private val dip = track(0f, 2f, -1f, 0f)
private val follow = track(0f, 0f, 3f, 0f)
private val lift = track(0f, 0f, 1f, .8f, 0f, 0f, 0f)
private val stretchX = track(1f, 1.036f, .97f, 1f, 1.055f, .99f, 1f)
private val stretchY = track(1f, .94f, 1.025f, 1f, .935f, 1.01f, 1f)
private val ground = track(1f, 1.05f, .68f, .71f, 1.12f, 1f, 1f)
private val earLag = track(0f, 1f, -2f, 0f)

internal fun PandaGesture.poseAt(ms: Float): PandaPose {
    if (!ms.isFinite() || ms <= 0f || ms >= durationMs) return rest
    fun beat(duration: Float, delay: Float = 0f) = hskTrack(pulse, (ms - delay) / duration)
    fun blink(delay: Float) = 1f - .92f * beat(142f, delay)
    fun arm(angle: Float, duration: Float, delay: Float = 0f): Float {
        val t = (ms - delay) / duration
        return angle * hskTrack(nod, t) - hskTrack(follow, t)
    }
    return when (this) {
        PandaGesture.Still -> rest
        PandaGesture.LookLeft, PandaGesture.LookRight, PandaGesture.Listen, PandaGesture.Think -> {
            val breath = beat(2300f)
            val gaze = beat(1180f, 200f)
            val left = this == PandaGesture.LookLeft || this == PandaGesture.Think
            val angle = when (this) {
                PandaGesture.Listen -> 9f
                PandaGesture.Think -> -7f
                else -> if (left) -2f else 2f
            }
            PandaPose(
                breath = breath,
                gazeX = if (left) -gaze else gaze,
                gazeY = if (this == PandaGesture.Think) -gaze else gaze,
                lid = blink(if (left) 1330f else 1510f),
                tilt = angle * breath,
                headY = -1.6f * breath,
                earY = if (this == PandaGesture.Listen) -1.4f * beat(650f, 210f) else 0f,
            )
        }
        PandaGesture.Nod, PandaGesture.EncourageLeft, PandaGesture.EncourageRight -> {
            val proud = this == PandaGesture.Nod
            val duration = if (proud) 465f else 745f
            val angle = if (proud) 6f else if (this == PandaGesture.EncourageLeft) -7f else 7f
            val offer = 42f * beat(630f, 110f)
            PandaPose(
                tilt = angle * hskTrack(nod, ms / duration),
                headY = hskTrack(dip, ms / duration),
                earTilt = -.5f * angle * beat(.8f * duration, .16f * duration),
                lid = if (proud) 1f else blink(400f),
                leftArm = if (proud) -arm(8f, 478f) else if (angle < 0f) offer else 0f,
                rightArm = if (proud) arm(8f, 478f, 45f) else if (angle > 0f) -offer else 0f,
            )
        }
        PandaGesture.Hop, PandaGesture.Streak -> {
            val big = this == PandaGesture.Streak
            val t = ms / durationMs
            val angle = if (big) 24f else 12f
            val sweep = if (big) 605f else 467f
            PandaPose(
                width = hskTrack(stretchX, t),
                height = hskTrack(stretchY, t),
                bodyY = -(if (big) 6f else 4f) * hskTrack(lift, t),
                shadow = hskTrack(ground, t),
                feet = 6f * hskTrack(pulse, (t - .22f) / .48f),
                earY = hskTrack(earLag, (t - .26f) / .7f),
                tilt = if (big) 6f * beat(530f, 58f) else 0f,
                lid = if (big) 1f else blink(286f),
                leftArm = -arm(angle, sweep),
                rightArm = arm(angle, sweep, 45f),
            )
        }
    }
}
