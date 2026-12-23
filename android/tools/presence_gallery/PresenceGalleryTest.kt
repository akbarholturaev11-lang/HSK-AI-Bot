package com.pomp.hskai.widget

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Rect
import android.graphics.Typeface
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
import com.pomp.hskai.core.notify.StreakCardViews
import java.io.File
import java.time.LocalDate
import kotlinx.serialization.json.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

/** Midnight as the layouts take it, for a card drawn a moment after [minute] of the day. */
private fun midnight(minute: Int) = android.os.SystemClock.elapsedRealtime() + (24 * 60 - minute) * 60_000L - 100

/** Paparazzi moves the clock between drawing and picture, so the running time is written out as it stood. */
private fun still(view: View) {
    if (view is android.widget.Chronometer) {
        val left = (view.base - android.os.SystemClock.elapsedRealtime()) / 1000
        view.stop()
        view.text = android.text.format.DateUtils.formatElapsedTime(left)
    }
    if (view is ViewGroup) for (i in 0 until view.childCount) still(view.getChildAt(i))
}

private object Golden {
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
        countdown = raw["countdown"]?.jsonPrimitive?.booleanOrNull == true,
    )

    val cases: Map<String, PresenceFacts> = golden["cases"]!!.jsonArray.associate {
        it.jsonObject["name"].str()!! to facts(it.jsonObject["facts"]!!.jsonObject)
    }

    /** Every look of the catalog. A case shows the one look its learner gets that day; other learners get the others. */
    fun looks(): List<Pair<String, PresenceFacts>> {
        val shown = cases.values.map { HomePresence.project(it).medium.key }.toMutableSet()
        val others = cases.values.flatMap { base ->
            (0 until 200).mapNotNull { n ->
                val other = base.copy(key = "gallery-$n")
                HomePresence.project(other).medium.key.takeIf { shown.add(it) }?.let { "look_" + it.removePrefix("medium.") to other }
            }
        }
        val every = HomePresence.CATALOG.flatMap { (state, looks) -> looks.indices.map { "medium.$state.$it" } }.toSet()
        check(shown == every) { "looks without a render: ${every - shown}" }
        return cases.toList() + others
    }
}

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

    private fun dp(v: Int) = (v * paparazzi.context.resources.displayMetrics.density).toInt()

    private val report = FitReport(locale)

    /** The countdown of the reminder card and of the widgets' last hour, every size beside each other. */
    @Test fun countdown() {
        val ctx = paparazzi.context
        fun sheet() = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#2B3A4A"))
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        val cards = mutableListOf<Pair<String, View>>()
        fun place(sheet: LinearLayout, name: String, views: android.widget.RemoteViews, w: Int, h: Int) {
            val card = views.apply(ctx, FrameLayout(ctx)).also(::still)
            sheet.addView(card, LinearLayout.LayoutParams(dp(w), if (h > 0) dp(h) else ViewGroup.LayoutParams.WRAP_CONTENT)
                .apply { bottomMargin = dp(10) })
            cards += name to card
        }
        fun pair(sheet: LinearLayout, stage: Int, framed: Boolean) {
            val name = if (framed) "framed" else "old"
            val at = midnight(21 * 60 + 57)
            val width = if (framed) 330 else 387
            place(sheet, "card_small_$name", StreakCardViews.folded(ctx, stage, at, framed), width, if (framed) 48 else 64)
            place(sheet, "card_big_$name", StreakCardViews.open(ctx, stage, at, framed), width, 0)
        }
        // Android 12 and newer, in the three lights of the evening; then the older frame and the square widget.
        val now = sheet()
        for (stage in 0..2) pair(now, stage, framed = true)
        paparazzi.snapshot(now, "countdown_card")
        val before = sheet()
        pair(before, 0, framed = false)
        val last = LastHour(HomePresence.project(Golden.cases.getValue("last_hour_starts_at_23")), midnight(23 * 60 + 1))
        place(before, "widget_square", LastHourViews.build(ctx, last, LastHourViews.Size.SQUARE, null), 172, 222)
        paparazzi.snapshot(before, "countdown_old")
        cards.forEach { (name, card) -> report.inspect("countdown", name, card) }
        File(System.getProperty("user.dir"), "build/gallery-countdown-$locale.tsv").writeText(report.text())
    }

    @Test fun gallery() {
        val ctx = paparazzi.context
        for ((name, facts) in Golden.looks()) {
            val frame = HomePresence.project(facts)
            val row = LinearLayout(ctx).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundColor(Color.parseColor("#2B3A4A"))
                setPadding(dp(12), dp(12), dp(12), dp(12))
            }
            val cards = mutableListOf<Pair<String, View>>()
            for ((size, w, h) in listOf(Triple(PresenceSize.MEDIUM, 359, 169), Triple(PresenceSize.SMALL, 172, 104))) {
                val holder = FrameLayout(ctx)
                val views = HomePresenceViews.build(ctx, frame, size, null, midnight(facts.minute))
                val card = views.apply(ctx, holder).also(::still)
                holder.addView(card, FrameLayout.LayoutParams(dp(w), dp(h)))
                row.addView(holder, LinearLayout.LayoutParams(dp(w), dp(h)).apply { bottomMargin = dp(12) })
                cards += size.name.lowercase() to card
            }
            paparazzi.snapshot(row, name)
            cards.forEach { (size, card) -> report.inspect(name, size, card) }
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
        looks.forEach { (size, card) -> report.inspect("first_look", size, card) }
        File(System.getProperty("user.dir"), "build/gallery-report-$locale.tsv").writeText(report.text())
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

/** Flags text that is cut, split, too wide or taller than its box, and anything the panda is drawn over. */
private class FitReport(private val locale: String) {
    private val report = StringBuilder()

    fun text() = report.toString()

    private fun inside(view: View, root: View): Rect {
        val rect = Rect(0, 0, view.width, view.height)
        (root as ViewGroup).offsetDescendantRectToMyCoords(view, rect)
        return rect
    }

    /** The share of [rect] the panda's own drawing covers, in the card's pixels. */
    private fun covered(panda: Bitmap, rect: Rect): Float {
        val r = Rect(rect)
        if (!r.intersect(0, 0, panda.width, panda.height)) return 0f
        var hits = 0
        for (y in r.top until r.bottom) for (x in r.left until r.right) if (Color.alpha(panda.getPixel(x, y)) > 128) hits++
        return hits / (rect.width() * rect.height()).toFloat()
    }

    fun inspect(case: String, size: String, root: View) {
        val panda = Bitmap.createBitmap(root.width, root.height, Bitmap.Config.ARGB_8888)
        (root.findViewById<View>(R.id.presence_panda) ?: root.findViewById(R.id.streak_card_panda)).let { view ->
            val at = inside(view, root)
            Canvas(panda).apply { translate(at.left.toFloat(), at.top.toFloat()) }.also(view::draw)
        }
        val inks = mutableListOf<Pair<String, Rect>>()
        fun line(name: String, lines: Any?, sp: Float, text: String, flags: List<String>) =
            report.append("$locale\t$case\t$size\t$name\tlines=$lines\tsp=${"%.1f".format(sp)}\t\"$text\"\t${flags.joinToString(",").ifEmpty { "ok" }}\n")
        fun walk(v: View) {
            if (v.visibility != View.VISIBLE) return
            if (v is TextView && v.text.isNotEmpty()) {
                val layout = v.layout
                val name = v.resources.getResourceEntryName(v.id)
                val rows = 0 until (layout?.lineCount ?: 0)
                val clipped = layout != null && (rows.any { layout.getEllipsisCount(it) > 0 } || layout.getLineEnd(layout.lineCount - 1) < v.text.length)
                val split = layout != null && rows.any {
                    val end = layout.getLineEnd(it)
                    end in 1 until v.text.length && v.text[end - 1].isLetterOrDigit() && v.text[end].isLetterOrDigit()
                }
                val bottomOver = (layout?.height ?: 0) > v.height - v.totalPaddingTop - v.totalPaddingBottom + 1
                // The numeral's line box stands out of its row on a short card; the digits themselves must not.
                val row = (v.parent as? View)?.takeIf { v.id == R.id.presence_count }
                val cut = row != null && (v.top + v.baseline > row.height || v.top + v.baseline - v.paint.textSize * 0.71f < 0)
                // Autosize rounds: a pixel or two inside the text's own padding is not an overflow.
                val wide = layout != null && rows.any { layout.getLineMax(it) > v.width - v.totalPaddingLeft - v.totalPaddingRight + minOf(2f, 1f + v.paddingLeft) }
                val at = inside(v, root)
                val outside = row == null && (at.left < 0 || at.top < 0 || at.right > root.width + 1 || at.bottom > root.height + 1)
                val ink = rows.map {
                    val top = at.top + v.totalPaddingTop + (v.height - v.totalPaddingTop - v.totalPaddingBottom - layout!!.height) / 2 *
                        (if (v.gravity and android.view.Gravity.VERTICAL_GRAVITY_MASK == android.view.Gravity.CENTER_VERTICAL) 1 else 0)
                    val base = top + layout.getLineBaseline(it)
                    val left = at.left + v.totalPaddingLeft
                    Rect(left + layout.getLineLeft(it).toInt(), base - (v.paint.textSize * 0.7f).toInt(),
                        left + layout.getLineRight(it).toInt(), base)
                }
                // On the short card the last hour's time stands on the tips of the ears, as the owner approved it: it is
                // drawn over them, white on red. More than that would be on the face.
                val under = ink.any { covered(panda, it) > if (v.id == R.id.presence_time) 0.3f else 0.01f }
                val touched = inks.firstOrNull { (_, other) -> ink.any { Rect.intersects(it, other) } }?.first
                ink.forEach { inks += name to it }
                line(name, layout?.lineCount, v.textSize / v.resources.displayMetrics.scaledDensity, v.text.toString(), listOfNotNull(
                    "ellipsized".takeIf { clipped }, "too wide".takeIf { wide }, "outside card".takeIf { outside },
                    "taller than box".takeIf { bottomOver }, "digits cut".takeIf { cut }, "word split".takeIf { split }, "under the panda".takeIf { under }, touched?.let { "on $it" }))
            }
            if (v is ImageView && v.id in DOTS) {
                val at = inside(v, root)
                val r = minOf(at.width(), at.height()) / 2
                val under = covered(panda, Rect(at.centerX() - r, at.centerY() - r, at.centerX() + r, at.centerY() + r)) > 0.01f
                line(v.resources.getResourceEntryName(v.id), 0, r * 2 / v.resources.displayMetrics.density, "", listOfNotNull("under the panda".takeIf { under }))
            }
            if (v is ViewGroup) for (i in 0 until v.childCount) walk(v.getChildAt(i))
        }
        walk(root)
    }

    private companion object {
        val DOTS = setOf(R.id.presence_day0_dot, R.id.presence_day1_dot, R.id.presence_day2_dot, R.id.presence_day3_dot, R.id.presence_day4_dot,
            R.id.presence_day_dot)
    }
}

/**
 * The same looks in the cells other launchers and phones give, at three font sizes. The first
 * emulator pass found today's circle behind the panda on narrow cards: this is that check.
 */
@RunWith(Parameterized::class)
class PresenceSizesTest(private val locale: String, private val font: Float) {
    companion object {
        @JvmStatic @Parameterized.Parameters(name = "{0}_{1}")
        fun cells() = listOf("uz", "ru", "tg").flatMap { l -> listOf(1f, 1.3f, 2f).map { arrayOf<Any>(l, it) } }

        /** The square widget has no golden size of its own; its last hour is checked in the cells it gets. */
        val SQUARES = listOf(172 to 222, 140 to 222, 137 to 240, 152 to 194, 120 to 150, 204 to 210)

        val PICTURED = setOf("last_hour_starts_at_23", "signed_out_never_shows_an_old_account", "study_time_late_step", "freeze_kept_yesterday",
            "away_a_month", "secured_today", "record_thousand_days")

        /** Card sizes in dp, 4x2 and 2x1 of one launcher, by the width of the screen they were seen on. */
        val CELLS = mapOf(
            411 to listOf(
                "reference" to listOf(359 to 169, 172 to 104),
                "grid_5x5" to listOf(292 to 222, 140 to 104),
                "api28_launcher" to listOf(291 to 252, 137 to 117),
                "large_screen" to listOf(420 to 210, 204 to 98)),
            320 to listOf(
                "360dp_screen" to listOf(320 to 194, 152 to 90),
                "320dp_screen" to listOf(291 to 173, 137 to 80),
                "small_phone" to listOf(256 to 150, 120 to 68)))
    }

    private fun device(widthDp: Int) = DeviceConfig.PIXEL_6.copy(locale = locale, fontScale = font, softButtons = false,
        screenWidth = widthDp * DeviceConfig.PIXEL_6.density.dpiValue / 160)

    @get:Rule val paparazzi = Paparazzi(deviceConfig = device(411), renderingMode = SessionParams.RenderingMode.SHRINK,
        maxPercentDifference = 0.0)

    private fun dp(v: Int) = (v * paparazzi.context.resources.displayMetrics.density).toInt()

    @Test fun sizes() {
        val report = FitReport(locale)
        for ((screen, cells) in CELLS) {
            paparazzi.unsafeUpdateConfig(deviceConfig = device(screen))
            val ctx = paparazzi.context
            check(ctx.resources.configuration.screenWidthDp in screen - 1..screen + 1) { ctx.resources.configuration.screenWidthDp }
            val rows = mutableListOf<List<Bitmap>>()
            for ((name, facts) in Golden.looks()) {
                val frame = HomePresence.project(facts)
                val row = mutableListOf<Bitmap>()
                for ((cell, sizes) in cells) for ((size, at) in PresenceSize.entries.zip(
                    if (PresenceSize.entries[0] == PresenceSize.SMALL) sizes.reversed() else sizes)) {
                    for (own in listOf(true, false)) {
                    val card = HomePresenceViews.build(ctx, frame, size, null, midnight(facts.minute)).apply(ctx, FrameLayout(ctx)).also(::still)
                    if (!own) phoneFont(card)
                    // Twice: autosize settles its text on the pass after the first size is known, as in a launcher.
                    repeat(2) {
                        card.measure(View.MeasureSpec.makeMeasureSpec(dp(at.first), View.MeasureSpec.EXACTLY),
                            View.MeasureSpec.makeMeasureSpec(dp(at.second), View.MeasureSpec.EXACTLY))
                        card.layout(0, 0, dp(at.first), dp(at.second))
                    }
                    report.inspect(name, "${size.name.lowercase()}@$cell@$font@${if (own) "app" else "phone"}", card)
                    if (own && name in PICTURED) row += Bitmap.createBitmap(card.width, card.height, Bitmap.Config.ARGB_8888)
                        .also { card.draw(Canvas(it)) }
                    }
                }
                if (row.isNotEmpty()) rows += row
            }
            val last = LastHour(HomePresence.project(Golden.cases.getValue("last_hour_starts_at_23")), midnight(23 * 60 + 1))
            val row = mutableListOf<Bitmap>()
            fun check(name: String, views: android.widget.RemoteViews, w: Int, h: Int) {
                for (own in listOf(true, false)) {
                    val card = views.apply(ctx, FrameLayout(ctx)).also(::still)
                    if (!own) phoneFont(card)
                    repeat(2) {
                        card.measure(View.MeasureSpec.makeMeasureSpec(dp(w), View.MeasureSpec.EXACTLY), if (h > 0)
                            View.MeasureSpec.makeMeasureSpec(dp(h), View.MeasureSpec.EXACTLY) else View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
                        card.layout(0, 0, card.measuredWidth, card.measuredHeight)
                    }
                    report.inspect("countdown", "$name@${w}x$h@$font@${if (own) "app" else "phone"}", card)
                    if (own) row += Bitmap.createBitmap(card.width, card.height, Bitmap.Config.ARGB_8888).also { card.draw(Canvas(it)) }
                }
            }
            for ((w, h) in SQUARES) check("square", LastHourViews.build(ctx, last, LastHourViews.Size.SQUARE, null), w, h)
            rows += row.toList(); row.clear()
            for ((framed, w) in listOf(true to screen - 81, false to screen - 24)) {
                val at = midnight(20 * 60)
                val name = if (framed) "framed" else "old"
                check("card_small_$name", StreakCardViews.folded(ctx, 0, at, framed), w, if (framed) 48 else 64)
                check("card_big_$name", StreakCardViews.open(ctx, 0, at, framed), w, 0)
            }
            rows += row.toList()
            save(rows, "gallery-sizes-$locale-$font-$screen.png")
        }
        File(System.getProperty("user.dir"), "build/gallery-sizes-$locale-$font.tsv").writeText(report.text())
    }

    /** Newer launchers do not load an app's font: the same weights in the phone's own one. */
    private fun phoneFont(view: View) {
        if (view is TextView) view.typeface = Typeface.create(Typeface.DEFAULT, when (view.id) {
            R.id.presence_line -> 500
            R.id.presence_headline, R.id.presence_count -> 900
            R.id.presence_message -> if ((view.parent as LinearLayout).weightSum == 104f) 800 else 900
            else -> 800
        }, false)
        if (view is ViewGroup) for (i in 0 until view.childCount) phoneFont(view.getChildAt(i))
    }

    /** One picture: a row per look, a column per card. Half size, the snapshots of Paparazzi are smaller still. */
    private fun save(rows: List<List<Bitmap>>, name: String) {
        val gap = dp(8)
        val sheet = Bitmap.createBitmap(rows.maxOf { r -> r.sumOf { it.width + gap } } + gap,
            rows.sumOf { r -> r.maxOf { it.height } + gap } + gap, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet).apply { drawColor(Color.parseColor("#2B3A4A")) }
        var y = gap
        for (row in rows) {
            var x = gap
            for (card in row) { canvas.drawBitmap(card, x.toFloat(), y.toFloat(), null); x += card.width + gap }
            y += row.maxOf { it.height } + gap
        }
        File(System.getProperty("user.dir"), "build/$name").outputStream().use {
            Bitmap.createScaledBitmap(sheet, sheet.width / 2, sheet.height / 2, true).compress(Bitmap.CompressFormat.PNG, 100, it)
        }
    }
}
