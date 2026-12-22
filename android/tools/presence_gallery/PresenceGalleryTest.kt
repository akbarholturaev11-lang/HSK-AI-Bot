package com.pomp.hskai.widget

import android.graphics.Color
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import app.cash.paparazzi.DeviceConfig
import app.cash.paparazzi.Paparazzi
import com.android.ide.common.rendering.api.SessionParams
import com.pomp.hskai.R
import java.io.File
import java.time.LocalDate
import kotlinx.serialization.json.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

/**
 * Home presence gallery: every golden frame rendered through the real RemoteViews
 * layouts with layoutlib, in UZ/RU/TJ, plus the launcher icons, and a text report
 * that flags clipped, ellipsized or overflowing text.
 *
 * Not part of the app build: `android/tools/render_presence_gallery.py` copies the
 * project to a temporary folder, adds Paparazzi there and runs this class. A
 * layoutlib render is not a launcher screenshot.
 */
@RunWith(Parameterized::class)
class PresenceGalleryTest(private val locale: String) {
    companion object {
        @JvmStatic @Parameterized.Parameters(name = "{0}")
        fun locales() = listOf("uz", "ru", "tg")
    }

    @get:Rule val paparazzi = Paparazzi(
        deviceConfig = DeviceConfig.PIXEL_6.copy(locale = locale, softButtons = false),
        renderingMode = SessionParams.RenderingMode.SHRINK,
        maxPercentDifference = 0.0,
    )

    private val golden = Json.parseToJsonElement(requireNotNull(javaClass.classLoader?.getResourceAsStream(
        "home_presence_v1.json")).bufferedReader().readText()).jsonObject

    private fun JsonElement?.str(): String? = (this as? JsonPrimitive)?.contentOrNull
    private fun JsonElement?.int(): Int? = (this as? JsonPrimitive)?.intOrNull

    private fun facts(raw: JsonObject) = PresenceFacts(
        access = raw["access"].str()!!, state = raw["state"].str()!!,
        localDate = LocalDate.parse(raw["local_date"].str()), minute = raw["minute"].int()!!, key = raw["key"].str()!!,
        streak = raw["streak"].int() ?: 0, xp = raw["xp"].int() ?: 0,
        secured = raw["secured"]?.jsonPrimitive?.booleanOrNull == true,
        atRisk = raw["at_risk"]?.jsonPrimitive?.booleanOrNull == true,
        returnBand = raw["return_band"].int() ?: 0, special = raw["special"].str(),
        specialDays = raw["special_days"].int() ?: 0, freezes = raw["freezes"].int() ?: 0,
        repairUntil = raw["repair_until"].str()?.let(LocalDate::parse), repairStreak = raw["repair_streak"].int() ?: 0,
        recentDays = (raw["recent_days"] as? JsonArray).orEmpty().map {
            LocalDate.parse(it.jsonObject["date"].str()) to it.jsonObject["kind"].str()!!
        },
        lessonInProgress = raw["lesson_in_progress"]?.jsonPrimitive?.booleanOrNull == true,
        studyMinute = raw["study_minute"].int(), phase = raw["phase"].str() ?: "neutral",
    )

    private fun dp(v: Int) = (v * paparazzi.context.resources.displayMetrics.density).toInt()

    private val report = StringBuilder()

    private fun inspect(case: String, size: String, root: View) {
        fun walk(v: View) {
            if (v is TextView && v.visibility == View.VISIBLE && v.text.isNotEmpty()) {
                val layout = v.layout
                val name = v.resources.getResourceEntryName(v.id)
                val clipped = layout != null && ((0 until layout.lineCount).any { layout.getEllipsisCount(it) > 0 } || layout.getLineEnd(layout.lineCount - 1) < v.text.length)
                val split = layout != null && (0 until layout.lineCount - 1).any {
                    val end = layout.getLineEnd(it)
                    end in 1 until v.text.length && v.text[end - 1].isLetterOrDigit() && v.text[end].isLetterOrDigit()
                }
                val bottomOver = layout != null && layout.height > v.height - v.totalPaddingTop - v.totalPaddingBottom + 1
                val wide = layout != null && (0 until layout.lineCount).any { layout.getLineMax(it) > v.width - v.totalPaddingLeft - v.totalPaddingRight + 0.5f }
                val loc = IntArray(2); v.getLocationInWindow(loc)
                val outside = loc[0] < 0 || loc[1] < 0 || loc[0] + v.width > root.width + 1 || loc[1] + v.height > root.height + 1
                val flags = listOfNotNull("ellipsized".takeIf { clipped }, "too wide".takeIf { wide }, "outside card".takeIf { outside }, "taller than box".takeIf { bottomOver }, "word split".takeIf { split })
                report.append("$locale\t$case\t$size\t$name\tlines=${layout?.lineCount}\tsp=${"%.1f".format(v.textSize / v.resources.displayMetrics.scaledDensity)}\t\"${v.text}\"\t${flags.joinToString(",").ifEmpty { "ok" }}\n")
            }
            if (v is ViewGroup) for (i in 0 until v.childCount) walk(v.getChildAt(i))
        }
        walk(root)
    }

    @Test fun gallery() {
        val ctx = paparazzi.context
        val cases = golden["cases"]!!.jsonArray.associate {
            it.jsonObject["name"].str()!! to facts(it.jsonObject["facts"]!!.jsonObject)
        }
        val shown = cases.values.map { HomePresence.project(it).medium.key }.toMutableSet()
        // A case shows the one look its learner gets that day; other learners get the others.
        val others = cases.values.flatMap { base ->
            (0 until 200).mapNotNull { n ->
                val other = base.copy(key = "gallery-$n")
                HomePresence.project(other).medium.key.takeIf { shown.add(it) }?.let { "look_" + it.removePrefix("medium.") to other }
            }
        }
        val every = HomePresence.CATALOG.flatMap { (state, looks) -> looks.indices.map { "medium.$state.$it" } }.toSet()
        check(shown == every) { "looks without a render: ${every - shown}" }
        for ((name, facts) in cases.toList() + others) {
            val frame = HomePresence.project(facts)
            val row = LinearLayout(ctx).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundColor(Color.parseColor("#2B3A4A"))
                setPadding(dp(12), dp(12), dp(12), dp(12))
            }
            val cards = mutableListOf<Pair<String, View>>()
            for ((size, w, h) in listOf(Triple(PresenceSize.MEDIUM, 359, 169), Triple(PresenceSize.SMALL, 172, 104))) {
                val holder = FrameLayout(ctx)
                val views = HomePresenceViews.build(ctx, frame, size, null)
                val card = views.apply(ctx, holder)
                holder.addView(card, FrameLayout.LayoutParams(dp(w), dp(h)))
                row.addView(holder, LinearLayout.LayoutParams(dp(w), dp(h)).apply { bottomMargin = dp(12) })
                cards += size.name.lowercase() to card
            }
            paparazzi.snapshot(row, name)
            cards.forEach { (size, card) -> inspect(name, size, card) }
        }
        // What the system shows between an icon switch and the redraw (`initialLayout`).
        val first = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#2B3A4A"))
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        val looks = listOf(Triple(PresenceSize.MEDIUM, 359, 169), Triple(PresenceSize.SMALL, 172, 104)).map { (size, w, h) ->
            val card = android.view.LayoutInflater.from(ctx).inflate(size.layout, first, false)
            first.addView(card, LinearLayout.LayoutParams(dp(w), dp(h)).apply { bottomMargin = dp(12) })
            size.name.lowercase() to card
        }
        paparazzi.snapshot(first, "first_look")
        looks.forEach { (size, card) -> inspect("first_look", size, card) }
        File(System.getProperty("user.dir"), "build/gallery-report-$locale.tsv").writeText(report.toString())
    }

    /** One launcher icon as a launcher draws it: the 108 dp layers behind a round or a rounded-square mask. */
    private fun icon(ground: Int?, foreground: Int, sizeDp: Int, round: Boolean): ImageView {
        val ctx = paparazzi.context
        val px = dp(sizeDp); val full = px * 108 / 72; val off = (full - px) / 2
        val bmp = android.graphics.Bitmap.createBitmap(px, px, android.graphics.Bitmap.Config.ARGB_8888)
        val c = android.graphics.Canvas(bmp)
        val radius = if (round) px / 2f else px * 0.28f
        c.clipPath(android.graphics.Path().apply {
            addRoundRect(0f, 0f, px.toFloat(), px.toFloat(), radius, radius, android.graphics.Path.Direction.CW)
        })
        fun layer(id: Int, tint: Int? = null) = ctx.getDrawable(id)!!.apply {
            tint?.let { setTint(it) }
            setBounds(-off, -off, full - off, full - off)
        }.draw(c)
        if (ground == null) {
            c.drawColor(Color.parseColor("#E8DEF8"))
            layer(foreground, Color.parseColor("#4A4458"))
        } else {
            layer(ground)
            layer(foreground)
        }
        return ImageView(ctx).apply { setImageBitmap(bmp) }
    }

    @Test fun icons() {
        if (locale != "uz") return
        val ctx = paparazzi.context
        // Ground to face, as each adaptive icon pairs them; the last one is the themed knot.
        val icons = listOf(R.drawable.ic_launcher_background to R.drawable.ic_launcher_foreground,
            R.drawable.presence_icon_waiting_ground to R.drawable.panda_pose_iconwaiting,
            R.drawable.presence_icon_evening_ground to R.drawable.panda_pose_iconevening,
            R.drawable.presence_icon_at_risk_ground to R.drawable.presence_icon_at_risk_foreground,
            R.drawable.presence_icon_frozen_ground to R.drawable.panda_pose_iconfrozen,
            R.drawable.presence_icon_repair_ground to R.drawable.panda_pose_iconrepair,
            R.drawable.presence_icon_inactive_1_ground to R.drawable.panda_pose_iconasleep,
            R.drawable.presence_icon_inactive_2_ground to R.drawable.panda_pose_iconfaded,
            R.drawable.presence_icon_inactive_3_ground to R.drawable.panda_pose_iconpeeking,
            null to R.drawable.ic_launcher_monochrome)
        val sheet = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#2B3A4A"))
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        val gap = 8
        fun row(sizeDp: Int, round: Boolean, part: List<Pair<Int?, Int>>) {
            // The sheet is as wide as the device at most; a longer row would be cut without a word.
            check(dp(24) + part.size * dp(sizeDp + gap) <= ctx.resources.displayMetrics.widthPixels) { "icon row is cut" }
            sheet.addView(LinearLayout(ctx).apply {
                for ((ground, face) in part) addView(icon(ground, face, sizeDp, round),
                    LinearLayout.LayoutParams(dp(sizeDp), dp(sizeDp)).apply { marginEnd = dp(gap); bottomMargin = dp(gap) })
            })
        }
        for (round in listOf(true, false)) icons.chunked(5).forEach { row(66, round, it) }
        for (round in listOf(true, false)) row(30, round, icons)
        paparazzi.snapshot(sheet, "launcher_icons")
    }
}
