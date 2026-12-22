package com.pomp.hskai.core.design.components

import android.content.Context
import android.graphics.Canvas
import android.graphics.DashPathEffect
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.platform.LocalContext
import kotlin.math.floor
import kotlin.math.min
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * A Panda scene from the web, replayed.
 *
 * The scenes are written once, in `hsk-panda-results.js`; the files in
 * `assets/panda-results` are sampled from them by
 * `scripts/build_panda_result_scenes.mjs` (CI checks that they match). Nothing
 * here knows what a trophy is: it draws shapes and blends two sampled frames.
 */
internal class PandaReel private constructor(
    private val fps: Int,
    private val frames: Int,
    private val rest: Int,
    private val box: List<Float>,
    private val runs: List<Run>,
) {
    /** Consecutive frames with the same shapes. A track is one number, or one per frame. */
    private class Run(val from: Int, val length: Int, val shapes: List<Shape>, val tracks: Array<IntArray>)

    private class Shape(source: JsonObject, val first: Int) {
        val kind = source.getValue("k").jsonPrimitive.content
        val fill = source["f"]?.let { android.graphics.Color.parseColor(it.jsonPrimitive.content) }
        val stroke = source["s"]?.let { android.graphics.Color.parseColor(it.jsonPrimitive.content) }
        val cap = if ("c" in source) Paint.Cap.ROUND else Paint.Cap.BUTT
        val join = if ("j" in source) Paint.Join.ROUND else Paint.Join.MITER
        val dash = source["d"]?.let { d -> DashPathEffect(FloatArray(d.jsonArray.size) { d.jsonArray[it].jsonPrimitive.content.toFloat() }, 0f) }
        val points = first + 7 + if (stroke != null) 1 else 0
        val size = points - first + when (kind) {
            "E" -> 4
            "R" -> 5
            else -> kind.sumOf { c -> when (c) { 'M', 'L' -> 2; 'Q' -> 4; 'C' -> 6; else -> 0 }.toInt() }
        }
    }

    /** The time of the one pose shown while the system's animations are off. */
    val restSeconds: Float get() = rest.toFloat() / fps
    val seconds: Float get() = (frames - 1).toFloat() / fps

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val path = Path()
    private val matrix = Matrix()
    private val cells = FloatArray(9)

    /** [crop] shows a part of the scene (x, y, width, height), the web's `viewBox`. */
    fun draw(canvas: Canvas, width: Float, height: Float, at: Float, crop: List<Float>? = null) {
        val box = crop ?: this.box
        val time = (at * fps).coerceIn(0f, (frames - 1).toFloat())
        val frame = floor(time).toInt()
        val run = runs.last { it.from <= frame }
        val row = (frame - run.from).coerceIn(0, run.length - 1)
        val blend = if (row + 1 < run.length) time - frame else 0f
        fun value(index: Int): Float {
            val track = run.tracks[index]
            if (track.size == 1) return track[0].toFloat()
            return if (blend == 0f) track[row].toFloat() else track[row] + (track[row + 1] - track[row]) * blend
        }
        val scale = min(width / box[2], height / box[3])
        canvas.save()
        canvas.translate((width - box[2] * scale) / 2f, (height - box[3] * scale) / 2f)
        canvas.scale(scale, scale)
        canvas.translate(-box[0], -box[1])
        for (shape in run.shapes) {
            val i = shape.first
            val opacity = value(i + 6) / UNIT
            if (opacity <= 0f) continue
            cells[0] = value(i) / TURN; cells[1] = value(i + 2) / TURN; cells[2] = value(i + 4) / UNIT
            cells[3] = value(i + 1) / TURN; cells[4] = value(i + 3) / TURN; cells[5] = value(i + 5) / UNIT
            cells[6] = 0f; cells[7] = 0f; cells[8] = 1f
            matrix.setValues(cells)
            outline(shape) { value(it) / UNIT }
            canvas.save()
            canvas.concat(matrix)
            shape.fill?.let {
                paint.style = Paint.Style.FILL
                paint.color = it
                paint.alpha = (opacity * 255f + .5f).toInt()
                paint.pathEffect = null
                canvas.drawPath(path, paint)
            }
            shape.stroke?.let {
                paint.style = Paint.Style.STROKE
                paint.color = it
                paint.alpha = (opacity * 255f + .5f).toInt()
                paint.strokeWidth = value(i + 7) / UNIT
                paint.strokeCap = shape.cap
                paint.strokeJoin = shape.join
                paint.pathEffect = shape.dash
                canvas.drawPath(path, paint)
            }
            canvas.restore()
        }
        canvas.restore()
    }

    private inline fun outline(shape: Shape, value: (Int) -> Float) {
        path.rewind()
        var i = shape.points
        when (shape.kind) {
            "E" -> {
                val x = value(i); val y = value(i + 1); val rx = value(i + 2); val ry = value(i + 3)
                path.addOval(x - rx, y - ry, x + rx, y + ry, Path.Direction.CW)
            }
            "R" -> {
                val x = value(i); val y = value(i + 1); val r = value(i + 4)
                path.addRoundRect(x, y, x + value(i + 2), y + value(i + 3), r, r, Path.Direction.CW)
            }
            else -> for (command in shape.kind) when (command) {
                'M' -> { path.moveTo(value(i), value(i + 1)); i += 2 }
                'L' -> { path.lineTo(value(i), value(i + 1)); i += 2 }
                'Q' -> { path.quadTo(value(i), value(i + 1), value(i + 2), value(i + 3)); i += 4 }
                'C' -> { path.cubicTo(value(i), value(i + 1), value(i + 2), value(i + 3), value(i + 4), value(i + 5)); i += 6 }
                else -> path.close()
            }
        }
    }

    companion object {
        private const val UNIT = 100f
        private const val TURN = 10000f

        fun load(context: Context, name: String): PandaReel? = runCatching {
            parse(context.assets.open("panda-results/$name.json").bufferedReader().use { it.readText() })
        }.getOrNull()

        fun parse(text: String): PandaReel {
            val root = Json.parseToJsonElement(text).jsonObject
            require(root.int("v") == 1) { "Unknown reel version" }
            val structs = root.getValue("structs").jsonArray.map { struct ->
                var first = 0
                struct.jsonArray.map { source -> Shape(source.jsonObject, first).also { first += it.size } }
            }
            val runs = root.getValue("runs").jsonArray.map { item ->
                val run = item.jsonObject
                val length = run.int("n")
                val shapes = structs[run.int("s")]
                val tracks = run.getValue("v").jsonArray.map { track(it, length) }.toTypedArray()
                require(tracks.size == shapes.sumOf { it.size }) { "A run and its shapes disagree" }
                Run(run.int("from"), length, shapes, tracks)
            }
            require(runs.isNotEmpty() && runs.first().from == 0) { "Empty reel" }
            return PandaReel(root.int("fps"), root.int("frames"), root.int("rest"), root.getValue("box").jsonArray.map { it.jsonPrimitive.content.toFloat() }, runs)
        }

        private fun JsonObject.int(key: String): Int = getValue(key).jsonPrimitive.int

        /** One integer, or the first value and then the differences. */
        private fun track(source: JsonElement, length: Int): IntArray {
            if (source !is JsonArray) return intArrayOf(source.jsonPrimitive.int)
            require(source.size == length) { "A track is as long as its run" }
            var value = 0
            return IntArray(length) { i -> value += source[i].jsonPrimitive.int; value }
        }
    }
}

/**
 * Plays [name] once for a few seconds and leaves its last pose. With the
 * system's animations off it is one still pose. [onMissing] draws instead when
 * the scene cannot be read: an ending always has its Panda.
 */
@Composable
internal fun PandaReelStage(
    name: String,
    cue: Any?,
    motionOff: Boolean,
    modifier: Modifier = Modifier,
    /** A still frame for screenshots and tests. */
    frozenAt: Float? = null,
    crop: List<Float>? = null,
    onMissing: @Composable () -> Unit = {},
) {
    val context = LocalContext.current
    val loaded by produceState<Result<PandaReel?>?>(initialValue = null, name) {
        value = Result.success(withContext(Dispatchers.Default) { PandaReel.load(context, name) })
    }
    val result = loaded ?: return
    val reel = result.getOrNull()
    if (reel == null) {
        onMissing()
        return
    }
    var time by remember(reel, cue) { mutableFloatStateOf(frozenAt ?: if (motionOff) reel.restSeconds else 0f) }
    LaunchedEffect(reel, cue, motionOff, frozenAt) {
        if (motionOff || frozenAt != null) return@LaunchedEffect
        val begun = withFrameNanos { it }
        while (time < reel.seconds) withFrameNanos { time = (it - begun) / 1_000_000_000f }
    }
    Canvas(modifier) {
        drawIntoCanvas { reel.draw(it.nativeCanvas, size.width, size.height, time, crop) }
    }
}
