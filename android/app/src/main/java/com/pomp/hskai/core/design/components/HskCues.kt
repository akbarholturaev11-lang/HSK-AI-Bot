package com.pomp.hskai.core.design.components

import android.content.Context
import android.media.AudioManager
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin

/*
 * The sounds of the small moments: the score of the web module
 * (`course_v3_data/hsk-cues.js`), row for row, and the same arithmetic.
 * tests/test_hsk_cues_contract.py compares the rows, HskCuesTest the sound.
 *
 * Every sound is made here from these rows, there is no recording. The rhythm
 * follows the owner's reference; the notes are ours, the five tones of the
 * Chinese scale.
 */

internal enum class HskVoice { Pluck, Thud, Swell, Noise }

/** One sound: when it starts, how its tone moves, how loud and how long it is. */
internal class HskNote(val at: Int, val voice: HskVoice, val from: Int, val to: Int, val loud: Double, val length: Int)

/** One pulse in the hand; [strength] is 1-255. */
internal class HskBuzz(val at: Int, val length: Int, val strength: Int)

internal enum class HskMoment(val notes: List<HskNote>, val buzz: List<HskBuzz>) {
    /** A finger on a choice, one step of a wheel. */
    TICK(
        listOf(HskNote(0, HskVoice.Thud, 900, 700, 0.07, 26), HskNote(0, HskVoice.Noise, 3000, 3000, 0.05, 14)),
        listOf(HskBuzz(0, 10, 70)),
    ),

    /** A time is set: the clock ticks twice and rings. */
    SET(
        listOf(
            HskNote(0, HskVoice.Thud, 900, 700, 0.07, 26), HskNote(120, HskVoice.Thud, 900, 700, 0.07, 26),
            HskNote(240, HskVoice.Pluck, 784, 784, 0.14, 240), HskNote(330, HskVoice.Pluck, 1047, 1047, 0.14, 420),
        ),
        listOf(HskBuzz(0, 15, 90), HskBuzz(120, 15, 90), HskBuzz(240, 40, 200)),
    ),

    /** No: a code that belongs to nobody. */
    NO(
        listOf(HskNote(0, HskVoice.Pluck, 233, 233, 0.16, 170), HskNote(90, HskVoice.Pluck, 185, 185, 0.16, 220)),
        listOf(HskBuzz(0, 30, 160), HskBuzz(80, 30, 160)),
    ),

    /** The closed chest knocks while it is being opened; 200 ms that repeat. */
    RATTLE(
        listOf(
            HskNote(0, HskVoice.Thud, 180, 120, 0.13, 80), HskNote(0, HskVoice.Noise, 1400, 1400, 0.07, 30),
            HskNote(100, HskVoice.Thud, 165, 110, 0.1, 80), HskNote(100, HskVoice.Noise, 1100, 1100, 0.05, 30),
        ),
        listOf(HskBuzz(0, 60, 40), HskBuzz(100, 60, 40)),
    ),

    /** The lid flies up. */
    OPEN(
        listOf(
            HskNote(0, HskVoice.Thud, 205, 62, 0.34, 820), HskNote(0, HskVoice.Noise, 520, 520, 0.16, 270),
            HskNote(20, HskVoice.Noise, 2600, 2600, 0.05, 130),
        ),
        listOf(HskBuzz(0, 130, 230), HskBuzz(130, 170, 120), HskBuzz(300, 220, 60)),
    ),

    /** Coins one after another, each a step higher: five for a small prize. */
    POUR(
        listOf(
            HskNote(0, HskVoice.Pluck, 659, 659, 0.13, 370), HskNote(70, HskVoice.Pluck, 784, 784, 0.13, 370),
            HskNote(140, HskVoice.Pluck, 880, 880, 0.13, 370), HskNote(210, HskVoice.Pluck, 1047, 1047, 0.13, 410),
            HskNote(280, HskVoice.Pluck, 1319, 1319, 0.14, 780),
        ),
        listOf(
            HskBuzz(0, 30, 128), HskBuzz(70, 30, 102), HskBuzz(140, 30, 128), HskBuzz(210, 30, 102),
            HskBuzz(280, 40, 160),
        ),
    ),

    /** Nine coins for a big prize. */
    TREASURE(
        listOf(
            HskNote(0, HskVoice.Pluck, 523, 523, 0.12, 340), HskNote(70, HskVoice.Pluck, 587, 587, 0.12, 340),
            HskNote(140, HskVoice.Pluck, 659, 659, 0.12, 340), HskNote(210, HskVoice.Pluck, 784, 784, 0.12, 340),
            HskNote(280, HskVoice.Pluck, 880, 880, 0.12, 340), HskNote(350, HskVoice.Pluck, 1047, 1047, 0.12, 340),
            HskNote(420, HskVoice.Pluck, 1175, 1175, 0.12, 370), HskNote(490, HskVoice.Pluck, 1319, 1319, 0.12, 410),
            HskNote(560, HskVoice.Pluck, 1568, 1568, 0.13, 880),
        ),
        listOf(
            HskBuzz(0, 30, 128), HskBuzz(70, 30, 102), HskBuzz(140, 30, 128), HskBuzz(210, 30, 102),
            HskBuzz(280, 30, 128), HskBuzz(350, 30, 102), HskBuzz(420, 30, 128), HskBuzz(490, 30, 102),
            HskBuzz(560, 50, 170),
        ),
    ),

    /** A streak freeze: thin ice. */
    ICE(
        listOf(
            HskNote(0, HskVoice.Noise, 5200, 5200, 0.05, 140), HskNote(0, HskVoice.Pluck, 1568, 1568, 0.09, 510),
            HskNote(90, HskVoice.Pluck, 2093, 2093, 0.08, 540), HskNote(180, HskVoice.Pluck, 1760, 1760, 0.08, 580),
            HskNote(280, HskVoice.Pluck, 2349, 2349, 0.07, 1050), HskNote(280, HskVoice.Noise, 6500, 6500, 0.03, 290),
        ),
        listOf(HskBuzz(0, 20, 90), HskBuzz(90, 20, 110), HskBuzz(180, 20, 130), HskBuzz(280, 60, 180)),
    ),

    /** The month's badge: a small gong, then up the scale. */
    BADGE(
        listOf(
            HskNote(0, HskVoice.Thud, 131, 124, 0.24, 2000), HskNote(0, HskVoice.Pluck, 194, 194, 0.09, 2000),
            HskNote(0, HskVoice.Pluck, 274, 274, 0.06, 1700), HskNote(0, HskVoice.Noise, 900, 900, 0.06, 400),
            HskNote(160, HskVoice.Pluck, 523, 523, 0.11, 410), HskNote(240, HskVoice.Pluck, 659, 659, 0.11, 410),
            HskNote(320, HskVoice.Pluck, 784, 784, 0.11, 440), HskNote(400, HskVoice.Pluck, 1047, 1047, 0.13, 1190),
        ),
        listOf(HskBuzz(0, 160, 230), HskBuzz(160, 160, 90), HskBuzz(400, 60, 200)),
    ),

    /** A bar fills and stops. */
    FILL(
        listOf(HskNote(0, HskVoice.Swell, 190, 285, 0.12, 430), HskNote(445, HskVoice.Pluck, 523, 523, 0.1, 410)),
        listOf(HskBuzz(0, 215, 30), HskBuzz(215, 215, 60), HskBuzz(445, 30, 153), HskBuzz(505, 120, 50)),
    ),

    /** The same bar when it reaches its end. */
    FULL(
        listOf(
            HskNote(0, HskVoice.Swell, 190, 285, 0.12, 430), HskNote(445, HskVoice.Pluck, 784, 784, 0.14, 410),
            HskNote(520, HskVoice.Pluck, 1047, 1047, 0.14, 820),
        ),
        listOf(HskBuzz(0, 215, 40), HskBuzz(215, 215, 80), HskBuzz(445, 30, 255), HskBuzz(505, 200, 120)),
    ),

    /** One more chest for the month. */
    GAIN(
        listOf(HskNote(0, HskVoice.Pluck, 1568, 1568, 0.12, 370)),
        listOf(HskBuzz(0, 30, 190)),
    ),

    /** The finger throws the flame up: it gathers height for 880 ms. */
    SOAR(
        listOf(
            HskNote(0, HskVoice.Swell, 131, 523, 0.13, 880), HskNote(0, HskVoice.Noise, 620, 620, 0.05, 860),
            HskNote(290, HskVoice.Swell, 196, 784, 0.05, 590),
        ),
        listOf(
            HskBuzz(0, 290, 50), HskBuzz(290, 430, 170),
        ),
    ),

    /** It lands in its new colour; the sparks around it go out one after another. */
    EVOLVE(
        listOf(
            HskNote(0, HskVoice.Thud, 196, 52, 0.35, 1150), HskNote(0, HskVoice.Noise, 620, 620, 0.2, 900),
            HskNote(0, HskVoice.Noise, 2400, 2400, 0.06, 520), HskNote(0, HskVoice.Pluck, 392, 392, 0.09, 700),
            HskNote(90, HskVoice.Pluck, 523, 523, 0.1, 700), HskNote(163, HskVoice.Pluck, 659, 659, 0.1, 700),
            HskNote(235, HskVoice.Pluck, 784, 784, 0.1, 760), HskNote(325, HskVoice.Pluck, 1047, 1047, 0.12, 1100),
            HskNote(325, HskVoice.Pluck, 1319, 1319, 0.07, 1100), HskNote(840, HskVoice.Pluck, 1568, 1568, 0.05, 420),
            HskNote(1232, HskVoice.Pluck, 2093, 2093, 0.04, 420), HskNote(1566, HskVoice.Pluck, 1760, 1760, 0.03, 390),
        ),
        listOf(
            HskBuzz(0, 110, 255), HskBuzz(110, 420, 140), HskBuzz(840, 30, 120), HskBuzz(1232, 30, 90),
            HskBuzz(1566, 30, 60),
        ),
    ),

    /** A lesson lights one of the three flames that win the streak back. */
    STOKE(
        listOf(
            HskNote(0, HskVoice.Thud, 220, 110, 0.2, 170), HskNote(0, HskVoice.Noise, 900, 900, 0.05, 120),
            HskNote(0, HskVoice.Pluck, 587, 587, 0.1, 280), HskNote(133, HskVoice.Pluck, 880, 880, 0.12, 505),
        ),
        listOf(
            HskBuzz(0, 50, 180), HskBuzz(133, 30, 150),
        ),
    ),

    /** The lost streak is back: the flame gathers, catches at 420 ms, and the missed days are ticked from 780 ms. */
    REGAIN(
        listOf(
            HskNote(0, HskVoice.Swell, 165, 392, 0.1, 410), HskNote(0, HskVoice.Noise, 700, 700, 0.04, 390),
            HskNote(420, HskVoice.Thud, 180, 60, 0.33, 900), HskNote(420, HskVoice.Noise, 620, 620, 0.18, 800),
            HskNote(420, HskVoice.Pluck, 523, 523, 0.1, 560), HskNote(500, HskVoice.Pluck, 659, 659, 0.1, 560),
            HskNote(580, HskVoice.Pluck, 784, 784, 0.1, 600), HskNote(670, HskVoice.Pluck, 1047, 1047, 0.12, 1010),
            HskNote(780, HskVoice.Thud, 900, 700, 0.05, 30), HskNote(942, HskVoice.Thud, 900, 700, 0.05, 30),
            HskNote(1034, HskVoice.Thud, 900, 700, 0.05, 30),
        ),
        listOf(
            HskBuzz(0, 410, 60), HskBuzz(420, 150, 240), HskBuzz(570, 200, 130), HskBuzz(780, 16, 100),
            HskBuzz(942, 16, 100), HskBuzz(1034, 16, 120),
        ),
    ),

    /** Welcome back: a breath, then the badge of the double XP lands at 780 ms. */
    TWICE(
        listOf(
            HskNote(0, HskVoice.Noise, 1500, 1500, 0.05, 310), HskNote(0, HskVoice.Pluck, 523, 523, 0.09, 320),
            HskNote(90, HskVoice.Pluck, 659, 659, 0.09, 360), HskNote(780, HskVoice.Thud, 205, 82, 0.22, 380),
            HskNote(780, HskVoice.Pluck, 1047, 1047, 0.12, 420), HskNote(860, HskVoice.Pluck, 1568, 1568, 0.12, 630),
        ),
        listOf(
            HskBuzz(0, 20, 90), HskBuzz(90, 20, 100), HskBuzz(780, 60, 220), HskBuzz(860, 30, 140),
        ),
    ),

    /** A request flies away and lands. */
    ASK(
        listOf(
            HskNote(0, HskVoice.Pluck, 523, 523, 0.12, 270), HskNote(30, HskVoice.Noise, 1500, 1500, 0.05, 290),
            HskNote(230, HskVoice.Pluck, 784, 784, 0.13, 540),
        ),
        listOf(HskBuzz(0, 33, 140), HskBuzz(230, 33, 140)),
    ),

    /** Two become friends: two steps towards each other and a spark. */
    FRIENDS(
        listOf(
            HskNote(0, HskVoice.Pluck, 392, 392, 0.13, 260), HskNote(110, HskVoice.Pluck, 523, 523, 0.13, 260),
            HskNote(230, HskVoice.Thud, 160, 80, 0.16, 380), HskNote(230, HskVoice.Pluck, 659, 659, 0.13, 410),
            HskNote(300, HskVoice.Pluck, 784, 784, 0.13, 440), HskNote(370, HskVoice.Pluck, 1047, 1047, 0.14, 950),
        ),
        listOf(HskBuzz(0, 33, 138), HskBuzz(110, 33, 155), HskBuzz(230, 60, 230), HskBuzz(370, 30, 120)),
    ),

    /** Somebody stands behind a code. */
    FOUND(
        listOf(HskNote(0, HskVoice.Pluck, 659, 659, 0.11, 310), HskNote(70, HskVoice.Pluck, 880, 880, 0.12, 540)),
        listOf(HskBuzz(0, 20, 110), HskBuzz(70, 20, 130)),
    ),

    /** The streak flame catches while the finger lets go. */
    KINDLE(
        listOf(HskNote(0, HskVoice.Swell, 150, 330, 0.11, 360), HskNote(0, HskVoice.Noise, 700, 700, 0.04, 300)),
        listOf(HskBuzz(0, 180, 40), HskBuzz(180, 170, 90)),
    ),

    /** Then it burns; the count rolls under it at 450 ms. */
    BLAZE(
        listOf(
            HskNote(0, HskVoice.Thud, 180, 58, 0.34, 900), HskNote(0, HskVoice.Noise, 600, 600, 0.2, 1000),
            HskNote(0, HskVoice.Noise, 1800, 1800, 0.06, 500), HskNote(0, HskVoice.Pluck, 392, 392, 0.09, 700),
            HskNote(90, HskVoice.Pluck, 523, 523, 0.09, 700), HskNote(180, HskVoice.Pluck, 659, 659, 0.09, 700),
            HskNote(270, HskVoice.Pluck, 784, 784, 0.1, 900), HskNote(460, HskVoice.Thud, 900, 700, 0.05, 30),
            HskNote(520, HskVoice.Thud, 900, 700, 0.05, 30), HskNote(590, HskVoice.Thud, 900, 700, 0.05, 30),
            HskNote(670, HskVoice.Thud, 900, 700, 0.07, 40),
        ),
        listOf(
            HskBuzz(0, 150, 230), HskBuzz(150, 250, 130), HskBuzz(460, 12, 80), HskBuzz(520, 12, 80),
            HskBuzz(590, 12, 80), HskBuzz(670, 16, 120),
        ),
    ),

    /** Today joins the week. */
    TODAY(
        listOf(
            HskNote(0, HskVoice.Pluck, 784, 784, 0.12, 300), HskNote(70, HskVoice.Pluck, 1047, 1047, 0.13, 560),
        ),
        listOf(HskBuzz(0, 20, 120), HskBuzz(70, 25, 150)),
    ),

    /** A right answer, one step higher with each one in a row, five steps. */
    RIGHT1(
        listOf(
            HskNote(0, HskVoice.Pluck, 659, 659, 0.13, 240), HskNote(0, HskVoice.Noise, 3000, 3000, 0.03, 16),
            HskNote(58, HskVoice.Pluck, 880, 880, 0.14, 460),
        ),
        listOf(HskBuzz(0, 20, 110), HskBuzz(58, 25, 140)),
    ),

    RIGHT2(
        listOf(
            HskNote(0, HskVoice.Pluck, 784, 784, 0.13, 240), HskNote(0, HskVoice.Noise, 3000, 3000, 0.03, 16),
            HskNote(58, HskVoice.Pluck, 1047, 1047, 0.14, 470),
        ),
        listOf(HskBuzz(0, 20, 110), HskBuzz(58, 25, 140)),
    ),

    RIGHT3(
        listOf(
            HskNote(0, HskVoice.Pluck, 880, 880, 0.13, 240), HskNote(0, HskVoice.Noise, 3000, 3000, 0.03, 16),
            HskNote(58, HskVoice.Pluck, 1175, 1175, 0.14, 480),
        ),
        listOf(HskBuzz(0, 20, 125), HskBuzz(58, 25, 160)),
    ),

    RIGHT4(
        listOf(
            HskNote(0, HskVoice.Pluck, 1047, 1047, 0.12, 240), HskNote(0, HskVoice.Noise, 3000, 3000, 0.03, 16),
            HskNote(58, HskVoice.Pluck, 1319, 1319, 0.13, 490),
        ),
        listOf(HskBuzz(0, 20, 125), HskBuzz(58, 25, 160)),
    ),

    RIGHT5(
        listOf(
            HskNote(0, HskVoice.Pluck, 1175, 1175, 0.12, 240), HskNote(0, HskVoice.Noise, 3000, 3000, 0.03, 16),
            HskNote(58, HskVoice.Pluck, 1568, 1568, 0.13, 500),
        ),
        listOf(HskBuzz(0, 25, 140), HskBuzz(58, 30, 180)),
    ),

    /** Every fifth in a row sparks. */
    RUN5(
        listOf(
            HskNote(0, HskVoice.Noise, 5200, 5200, 0.05, 120), HskNote(0, HskVoice.Pluck, 1175, 1175, 0.12, 300),
            HskNote(80, HskVoice.Pluck, 1568, 1568, 0.12, 360), HskNote(165, HskVoice.Pluck, 1760, 1760, 0.12, 620),
        ),
        listOf(HskBuzz(0, 25, 160), HskBuzz(80, 25, 180), HskBuzz(165, 40, 220)),
    ),

    /** Every tenth goes on longer. */
    RUN10(
        listOf(
            HskNote(0, HskVoice.Noise, 5200, 5200, 0.06, 160), HskNote(0, HskVoice.Thud, 160, 80, 0.16, 420),
            HskNote(0, HskVoice.Pluck, 1175, 1175, 0.12, 300), HskNote(80, HskVoice.Pluck, 1568, 1568, 0.12, 330),
            HskNote(140, HskVoice.Pluck, 1760, 1760, 0.12, 330), HskNote(200, HskVoice.Pluck, 2093, 2093, 0.11, 360),
            HskNote(290, HskVoice.Pluck, 784, 784, 0.09, 330), HskNote(370, HskVoice.Pluck, 1568, 1568, 0.1, 400),
            HskNote(465, HskVoice.Pluck, 2349, 2349, 0.1, 640),
        ),
        listOf(
            HskBuzz(0, 40, 220), HskBuzz(80, 25, 180), HskBuzz(140, 25, 180), HskBuzz(200, 40, 220),
            HskBuzz(370, 25, 150), HskBuzz(465, 60, 200),
        ),
    ),

    /** The longest run ever. */
    RECORD(
        listOf(
            HskNote(0, HskVoice.Thud, 131, 124, 0.22, 900), HskNote(0, HskVoice.Noise, 900, 900, 0.06, 300),
            HskNote(90, HskVoice.Pluck, 523, 523, 0.11, 360), HskNote(165, HskVoice.Pluck, 659, 659, 0.11, 360),
            HskNote(240, HskVoice.Pluck, 784, 784, 0.11, 360), HskNote(315, HskVoice.Pluck, 1047, 1047, 0.12, 400),
            HskNote(400, HskVoice.Pluck, 1319, 1319, 0.12, 700), HskNote(400, HskVoice.Pluck, 1568, 1568, 0.08, 700),
        ),
        listOf(
            HskBuzz(0, 60, 230), HskBuzz(90, 20, 130), HskBuzz(165, 20, 140), HskBuzz(240, 20, 150),
            HskBuzz(315, 20, 160), HskBuzz(400, 120, 230),
        ),
    ),

    /** The lesson is over: the Panda is on its stage. */
    FINISH(
        listOf(
            HskNote(0, HskVoice.Swell, 262, 523, 0.07, 260), HskNote(230, HskVoice.Thud, 196, 70, 0.26, 520),
            HskNote(230, HskVoice.Noise, 900, 900, 0.07, 260), HskNote(250, HskVoice.Pluck, 523, 523, 0.11, 520),
            HskNote(340, HskVoice.Pluck, 659, 659, 0.11, 520), HskNote(430, HskVoice.Pluck, 784, 784, 0.11, 520),
            HskNote(540, HskVoice.Pluck, 1047, 1047, 0.12, 920), HskNote(540, HskVoice.Pluck, 1319, 1319, 0.07, 920),
        ),
        listOf(
            HskBuzz(0, 200, 40), HskBuzz(230, 60, 220), HskBuzz(340, 20, 130), HskBuzz(430, 20, 140),
            HskBuzz(540, 60, 200),
        ),
    ),

    /** A figure of the result lands. */
    TILE(
        listOf(HskNote(0, HskVoice.Thud, 260, 130, 0.18, 150), HskNote(0, HskVoice.Pluck, 784, 784, 0.07, 260)),
        listOf(HskBuzz(0, 25, 160)),
    ),

    /** A new Panda for the widget is thrown up from its place in the row and lands on the stage at 1100 ms. */
    UNLOCK(
        listOf(
            HskNote(0, HskVoice.Swell, 262, 523, 0.06, 420), HskNote(0, HskVoice.Pluck, 523, 523, 0.12, 420),
            HskNote(68, HskVoice.Pluck, 659, 659, 0.12, 460), HskNote(130, HskVoice.Pluck, 880, 880, 0.13, 640),
            HskNote(1100, HskVoice.Thud, 160, 62, 0.3, 520), HskNote(1100, HskVoice.Noise, 620, 620, 0.1, 220),
            HskNote(1170, HskVoice.Pluck, 1047, 1047, 0.12, 620), HskNote(1170, HskVoice.Pluck, 1319, 1319, 0.08, 680),
            HskNote(1240, HskVoice.Pluck, 1568, 1568, 0.07, 640),
        ),
        listOf(
            HskBuzz(0, 40, 110), HskBuzz(68, 30, 130), HskBuzz(130, 40, 160), HskBuzz(1100, 90, 235),
            HskBuzz(1210, 60, 120),
        ),
    ),

    /** A notification knocks on the drawn phone. Only the hand feels it: no sound asks for permission. */
    NUDGE(
        listOf(),
        listOf(HskBuzz(0, 75, 230), HskBuzz(175, 250, 130)),
    ),
    ;

    val lengthMillis: Int get() = notes.maxOfOrNull { it.at + it.length } ?: 0
}

internal const val HSK_CUE_RATE = 24_000
private const val FLOOR = 0.0001
private const val TAIL_MILLIS = 60

/** Loudness falls evenly to silence, noise is a fixed sequence: the web module's numbers. */
private fun FloatArray.add(note: HskNote) {
    val start = (note.at * HSK_CUE_RATE / 1000.0).roundToInt()
    val size = (note.length * HSK_CUE_RATE / 1000.0).roundToInt()
    val attack = 0.004 * HSK_CUE_RATE
    val turn = 2 * PI * note.from / HSK_CUE_RATE
    val alpha = sin(turn) / 2
    val b0 = alpha / (1 + alpha)
    val a1 = -2 * cos(turn) / (1 + alpha)
    val a2 = (1 - alpha) / (1 + alpha)
    var phase = 0.0
    var seed = 1L
    var x1 = 0.0
    var x2 = 0.0
    var y1 = 0.0
    var y2 = 0.0
    for (i in 0 until min(size, this.size - start)) {
        val part = i / size.toDouble()
        val gain = if (note.voice == HskVoice.Swell) {
            note.loud * part * min(1.0, (size - i) / (0.03 * HSK_CUE_RATE))
        } else {
            note.loud * min(1.0, i / attack) * (FLOOR / note.loud).pow(part)
        }
        val value = if (note.voice == HskVoice.Noise) {
            seed = seed * 16_807 % 2_147_483_647
            val x = seed / 1_073_741_823.5 - 1
            val y = b0 * (x - x2) - a1 * y1 - a2 * y2
            x2 = x1; x1 = x; y2 = y1; y1 = y
            y * 3
        } else {
            phase += 2 * PI * note.from * (note.to / note.from.toDouble()).pow(part) / HSK_CUE_RATE
            sin(phase) + when (note.voice) {
                HskVoice.Pluck -> 0.3 * (1 - part).pow(6) * sin(4 * phase)
                HskVoice.Swell -> 0.3 * sin(2 * phase)
                else -> 0.0
            }
        }
        this[start + i] += (gain * value).toFloat()
    }
}

/** The moment as sound; [millis] cuts it to an exact length for a loop. */
internal fun HskMoment.pcm(millis: Int = lengthMillis + TAIL_MILLIS): ShortArray {
    val mix = FloatArray((millis * HSK_CUE_RATE / 1000.0).roundToInt())
    notes.forEach(mix::add)
    return ShortArray(mix.size) { (mix[it].coerceIn(-1f, 1f) * Short.MAX_VALUE).roundToInt().toShort() }
}

/** The pulses as a `VibrationEffect.createWaveform` pattern, pauses included, up to [millis] for a loop. */
internal fun List<HskBuzz>.waveform(millis: Int = 0): Pair<LongArray, IntArray> {
    val timings = mutableListOf<Long>()
    val strengths = mutableListOf<Int>()
    var now = 0
    for (beat in this) {
        if (beat.at > now) { timings += (beat.at - now).toLong(); strengths += 0 }
        timings += beat.length.toLong(); strengths += beat.strength
        now = beat.at + beat.length
    }
    if (millis > now) { timings += (millis - now).toLong(); strengths += 0 }
    return timings.toLongArray() to strengths.toIntArray()
}

/** Plays a moment the way the phone is set: silent is silent, vibrate only vibrates. */
internal suspend fun hskPlay(context: Context, moment: HskMoment) {
    val ringer = hskRinger(context)
    if (ringer == AudioManager.RINGER_MODE_SILENT) return
    moment.buzz.waveform().let { (timings, strengths) -> hskVibrate(context, timings, strengths) }
    if (ringer == AudioManager.RINGER_MODE_NORMAL && moment.notes.isNotEmpty()) {
        hskPlayPcm(withContext(Dispatchers.Default) { moment.pcm() }, HSK_CUE_RATE)
    }
}

/** Repeats the first [millis] of a moment in the ear and in the hand until the coroutine ends. */
internal suspend fun hskPlayLoop(context: Context, moment: HskMoment, millis: Int) {
    val ringer = hskRinger(context)
    if (ringer == AudioManager.RINGER_MODE_SILENT) return
    try {
        moment.buzz.waveform(millis).let { (timings, strengths) -> hskVibrate(context, timings, strengths, repeat = 0) }
        if (ringer == AudioManager.RINGER_MODE_NORMAL) hskPlayPcm(moment.pcm(millis), HSK_CUE_RATE, loop = true)
        awaitCancellation()
    } finally {
        runCatching { hskVibrator(context)?.cancel() }
    }
}

/** Outlives the screen it was tapped on: a moment rings on while its sheet closes. */
private val cueScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

/** For taps: plays without waiting, and a wheel turned fast does not rattle. */
internal class HskCuePlayer(private val context: Context) {
    private var ticked = 0L

    fun play(moment: HskMoment) {
        cueScope.launch { hskPlay(context, moment) }
    }

    fun tick() {
        val now = System.nanoTime() / 1_000_000
        if (now - ticked < TICK_GAP_MILLIS) return
        ticked = now
        play(HskMoment.TICK)
    }

    private companion object {
        const val TICK_GAP_MILLIS = 45
    }
}

@Composable
internal fun rememberHskCues(): HskCuePlayer {
    val context = LocalContext.current.applicationContext
    return remember(context) { HskCuePlayer(context) }
}
