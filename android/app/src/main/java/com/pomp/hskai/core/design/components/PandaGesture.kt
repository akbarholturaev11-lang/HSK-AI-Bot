package com.pomp.hskai.core.design.components

import androidx.compose.animation.core.CubicBezierEasing

/**
 * Compose adapter for the lesson beats of hsk-character-motion.js. One clock
 * per cue. Positions are in the canonical 100 × 110 character coordinate space;
 * the animation never has to know the device's density or layout.
 */
internal enum class PandaGesture {
    Still, LookLeft, LookRight, Listen, Think, Nod, Hop, EncourageLeft, EncourageRight, Streak, Wave, Point, Hold, Write;

    val durationMs: Int
        get() = when (this) {
            Still -> 0
            LookLeft, LookRight, Listen, Think -> 2300
            Nod -> 640
            Hop -> 690
            EncourageLeft, EncourageRight -> 745
            Streak -> 760
            Wave -> 1120
            Point, Hold, Write -> 900
        }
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
    val rightScale: Float = 1f,
    val jaw: Float = 1f,
    val lean: Float = 0f,
    val bodyX: Float = 0f,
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
private val leanBack = track(0f, -7f, 7f, 4f, -2f, 0f)
private val rise = track(0f, 0f, -4f, -1f, 0f, 0f)
private val pump = track(102f, 132f, -10f, -4f, 11f, 0f)
private val fist = track(.76f, .82f, 1.06f, 1f, 1f, 1f)
private val counter = track(0f, -12f, 54f, 31f, 0f)
private val chin = track(0f, -5f, -14f, -9f, 4f, 0f)
private val chinY = track(0f, 2f, -2f, 0f, 0f, 0f)
private val cheer = track(.18f, .22f, 1.13f, .88f, 1f)
private val ears = track(0f, 2f, -2.4f, 1f, 0f)
private val waveWrist = track(0f, 14f, -9f, 15f, -7f, 0f)
private val pencilStroke = track(0f, -12f, 6f, -11f, 3f, 0f)
private val sweep = track(82f, 120f, 15f, -6f, 0f)

internal fun PandaGesture.poseAt(ms: Float): PandaPose {
    if (!ms.isFinite() || ms < 0f || ms >= durationMs) return rest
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
        PandaGesture.Nod -> {
            // Counter-rotate the head while the shoulder punches upward.
            val t = ms / durationMs
            val head = (ms - 20f) / 620f
            val crouch = beat(256f)
            PandaPose(
                lean = hskTrack(leanBack, t),
                width = 1f + .05f * crouch,
                height = 1f - .09f * crouch,
                bodyX = 3f * beat(256f, 128f),
                bodyY = hskTrack(rise, t),
                tilt = hskTrack(chin, head),
                headY = hskTrack(chinY, head),
                earY = hskTrack(ears, (ms - 79f) / 435f),
                jaw = hskTrack(cheer, ms / 565f),
                leftArm = hskTrack(counter, (ms - 65f) / 540f),
                rightArm = hskTrack(pump, t),
                rightScale = hskTrack(fist, t),
            )
        }
        PandaGesture.EncourageLeft, PandaGesture.EncourageRight -> {
            val duration = durationMs.toFloat()
            val angle = if (this == PandaGesture.EncourageLeft) -7f else 7f
            val offer = 42f * beat(630f, 110f)
            PandaPose(
                tilt = angle * hskTrack(nod, ms / duration),
                headY = hskTrack(dip, ms / duration),
                earTilt = -.5f * angle * beat(.8f * duration, .16f * duration),
                lid = blink(400f),
                leftArm = if (angle < 0f) offer else 0f,
                rightArm = if (angle > 0f) -offer else 0f,
            )
        }
        PandaGesture.Wave -> {
            val t = ms / durationMs
            PandaPose(leftArm = hskTrack(waveWrist, t), tilt = 5f * beat(1080f), lid = blink(765f),
                headY = -1.2f * beat(450f), earY = 1.1f * beat(480f, 90f))
        }
        PandaGesture.Point, PandaGesture.Hold, PandaGesture.Write -> {
            val t = ms / durationMs
            val writing = this == PandaGesture.Write
            val holding = this == PandaGesture.Hold
            PandaPose(
                gazeX = if (holding || writing) 0f else -1.6f * beat(780f),
                gazeY = if (writing) 2f * beat(820f) else 0f,
                tilt = (if (holding) 6f else -5f) * beat(835f),
                leftArm = if (holding) 0f else 12f * beat(650f),
                rightArm = if (writing) hskTrack(pencilStroke, t) else 0f,
                lid = blink(700f),
                headY = if (holding) 1.7f * beat(650f) else -1f * beat(650f),
            )
        }
        PandaGesture.Hop, PandaGesture.Streak -> {
            val big = this == PandaGesture.Streak
            val t = ms / durationMs
            PandaPose(
                width = hskTrack(stretchX, t),
                height = hskTrack(stretchY, t),
                bodyY = -(if (big) 10f else 9f) * hskTrack(lift, t),
                shadow = hskTrack(ground, t),
                feet = 6f * hskTrack(pulse, (t - .22f) / .48f),
                earY = hskTrack(earLag, (t - .26f) / .7f),
                tilt = if (big) 8f * beat(610f, 58f) else -9f * hskTrack(nod, ms / 600f),
                headY = if (big) 0f else hskTrack(dip, ms / 600f),
                earTilt = if (big) 0f else 4.5f * beat(480f, 96f),
                lid = if (big) 1f else blink(286f),
                leftArm = if (big) -arm(32f, 690f) else -hskTrack(sweep, ms / 620f),
                rightArm = if (big) arm(32f, 690f, 45f) else hskTrack(sweep, (ms - 55f) / 620f),
            )
        }
    }
}
