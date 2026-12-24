package com.pomp.hskai.widget

import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.res.Configuration
import android.os.Bundle
import android.util.TypedValue
import android.widget.RemoteViews
import androidx.glance.appwidget.AndroidRemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalSize
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.appWidgetBackground
import androidx.glance.appwidget.compose
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.*
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.settings.AppThemeMode
import com.pomp.hskai.core.time.PhoneLook
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withTimeoutOrNull

class HskAiSmartWidget internal constructor(private val sample: WidgetSample?) : GlanceAppWidget() {
    constructor() : this(null)

    companion object {
        // A running Glance session can ignore an update with unchanged Preferences.
        // Explicit redraws must still re-evaluate expiry, local day and device zone.
        private val renderClock = MutableStateFlow<PhoneLook?>(null)
        internal fun advanceClock(context: Context) { renderClock.value = PhoneLook.of(context) }

        /**
         * Draws a placed widget here and now. Glance's own update asks for a job, and a phone with a dark screen
         * may hold jobs back until somebody lights it: the last hour's clock would still be running then.
         */
        internal suspend fun drawNow(context: Context, id: GlanceId) {
            val manager = AppWidgetManager.getInstance(context)
            val number = GlanceAppWidgetManager(context).getAppWidgetId(id)
            val views = try {
                withTimeoutOrNull(DRAW_MILLIS) {
                    HskAiSmartWidget().compose(context, id, manager.getAppWidgetOptions(number))
                }
            } catch (stopped: CancellationException) { throw stopped } catch (_: Exception) { null }
            if (views != null) manager.updateAppWidget(number, views) else HskAiSmartWidget().update(context, id)
        }

        private const val DRAW_MILLIS = 5_000L
    }

    override val sizeMode = SizeMode.Exact

    /** Two by two cells on a common phone. */
    private val PLACED_SIZE = DpSize(160.dp, 200.dp)

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val app = context.applicationContext as HskAiApplication
        val initial = app.widgetStore.read()
        val initialTheme = app.appSettings.themeMode.first()
        advanceClock(context)
        provideContent {
            val stored by app.widgetStore.state.collectAsState(initial)
            val theme by app.appSettings.themeMode.collectAsState(initialTheme)
            val look by renderClock.collectAsState()
            val now = stored.now(look ?: PhoneLook.of(context)).drawn(asleep(context))
            val session = stored.on(now.at)
            val dark = theme == AppThemeMode.DARK || (theme == AppThemeMode.SYSTEM &&
                context.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES)
            val access = WidgetStateResolver.resolve(session, now.at)
            // The launcher's «add» window asks for the smallest size the widget may ever have, a strip;
            // the widget lands as a square, so the window shows that one.
            CompositionLocalProvider(LocalSize provides if (sample != null) PLACED_SIZE else LocalSize.current) {
                if (sample != null && sample.replaces(access)) {
                    WidgetContent(AppLocale.wrap(context), sample.session, WidgetAccess.ACTIVE, dark, sample.visual)
                    return@CompositionLocalProvider
                }
                val visual = WidgetVisualResolver.resolve(session, now.at)
                WidgetContent(
                    context = AppLocale.wrap(context),
                    session = session,
                    access = access,
                    dark = dark,
                    visual = visual,
                    // One rule with the 2x1 and 4x2 cards, so the three can never tell different things.
                    lastHour = HomePresence.project(HomePresence.facts(session, access, visual, now, false))
                        .takeIf(PresenceFrame::countdown)
                        ?.let { LastHour(it, StreakCountdown.midnightSinceBoot(now)) },
                )
            }
        }
    }
}

/**
 * The picture a screen has just promised, for the launcher's own «add» window.
 *
 * In the onboarding nobody is signed in yet, so the widget itself could only say «link your account» there.
 * A placed widget never draws it, and a learner's own card always goes before it.
 */
internal data class WidgetSample(val scene: Int, val days: Int) {
    fun replaces(access: WidgetAccess) = access == WidgetAccess.UNLINKED || access == WidgetAccess.STALE

    val session get() = WidgetSession(linked = true, snapshot = WidgetSnapshot(
        fetchedAtMillis = 0, localDay = "", zoneId = "", level = "", lessonOrder = null, xp = 0, streak = days,
        dayComplete = true, foundationRequired = false, streakRecordedToday = true))

    val visual get() = WidgetVisual(WidgetVisualState.COMPLETED, variant = 0, streakSecured = true, scene = scene)
}

internal data class WidgetCopy(val message: String, val counter: String, val streakDescription: String)

/** Both launcher and install preview use the same truthful counter and copy. */
internal fun widgetCopy(
    context: Context,
    session: WidgetSession,
    access: WidgetAccess,
    visual: WidgetVisual,
): WidgetCopy {
    val asset = WidgetArt.assetFor(access, visual)
    val milestone = visual.special
        ?.takeIf { access == WidgetAccess.ACTIVE && it.kind == WidgetSpecialKind.MILESTONE }
    val message = if (milestone != null) context.getString(asset.text, milestone.days)
        else context.getString(asset.text)
    val permitted = access == WidgetAccess.FOUNDATION || access == WidgetAccess.ACTIVE
    val streak = session.snapshot?.streak?.takeIf { permitted && it >= 0 }
    return WidgetCopy(message, streak?.toString() ?: "HSK AI",
        streak?.let { context.resources.getQuantityString(R.plurals.widget_personal_streak_days,it,it) } ?: "HSK AI")
}

/** The launcher and Compose preview share the same rounded native typography. */
internal fun widgetHeaderViews(context: Context,copy: WidgetCopy,compact: Boolean,wide: Boolean,
                               palette: WidgetPandaArt.Palette): RemoteViews {
    val outlineIds=listOf(R.id.widget_streak_outline_n,R.id.widget_streak_outline_ne,
        R.id.widget_streak_outline_e,R.id.widget_streak_outline_se,R.id.widget_streak_outline_s,
        R.id.widget_streak_outline_sw,R.id.widget_streak_outline_w,R.id.widget_streak_outline_nw)
    return RemoteViews(context.packageName,R.layout.widget_streak_header).apply {
        setViewVisibility(R.id.widget_streak_flame,if(copy.counter=="HSK AI") android.view.View.GONE else android.view.View.VISIBLE)
        setImageViewResource(R.id.widget_streak_flame,if(palette.outlined) R.drawable.widget_streak_flame else if(palette.warning) R.drawable.widget_streak_flame_risk else R.drawable.widget_streak_flame_calm)
        for(id in outlineIds+R.id.widget_streak_count) {
            setTextViewText(id,copy.counter)
            setTextViewTextSize(id,TypedValue.COMPLEX_UNIT_SP,if(compact) 15f else if(wide) 28f else 20f)
        }
        outlineIds.forEach { setViewVisibility(it,if(palette.outlined) android.view.View.VISIBLE else android.view.View.GONE) }
        setTextColor(R.id.widget_streak_count,palette.counter.toArgb())
        setContentDescription(R.id.widget_streak_count,copy.streakDescription)
        setTextViewText(R.id.widget_streak_message,copy.message)
        setInt(R.id.widget_streak_message,"setMaxLines",if(compact) 1 else 2)
        setTextColor(R.id.widget_streak_message,palette.caption.toArgb())
        setTextViewTextSize(R.id.widget_streak_message,TypedValue.COMPLEX_UNIT_SP,if(wide) 12f else 9f)
    }
}

/** The flame and the days over a scene, [side] being the shorter side of the widget. */
private fun sceneCounterViews(context: Context, copy: WidgetCopy, side: Float): RemoteViews =
    RemoteViews(context.packageName, R.layout.widget_scene_counter).apply {
        setTextViewText(R.id.widget_scene_days, copy.counter)
        // A part of the picture: it keeps its place in it at every font size.
        setTextViewTextSize(R.id.widget_scene_days, TypedValue.COMPLEX_UNIT_DIP, side * SCENE_NUMBER)
        setContentDescription(R.id.widget_scene_days, copy.streakDescription)
    }

/** Shares of the widget's side, as in [SceneCard]. */
private const val SCENE_NUMBER = 0.2f
private const val SCENE_TOP = 0.055f

/** No scheduling, network calls or access decisions in the view. */
@Composable
internal fun WidgetContent(
    context: Context,
    session: WidgetSession,
    access: WidgetAccess,
    dark: Boolean,
    visual: WidgetVisual,
    lastHour: LastHour? = null,
) {
    val size = LocalSize.current
    val compact = size.height < 110.dp
    val wide = size.width >= 260.dp
    val palette = WidgetPandaArt.palette(dark,visual)

    val copy = widgetCopy(context, session, access, visual)

    // Every tap goes through CurrentLesson; MainActivity performs the fresh bearer/access check.
    val action = actionStartActivity(WidgetIntents.open(context, "widget"))
    if (lastHour != null) {
        Box(modifier = GlanceModifier.fillMaxSize().cornerRadius(20.dp).clickable(action)) {
            AndroidRemoteViews(LastHourViews.build(context, lastHour, when {
                compact -> LastHourViews.Size.SMALL
                wide -> LastHourViews.Size.MEDIUM
                else -> LastHourViews.Size.SQUARE
            }, null), modifier = GlanceModifier.fillMaxSize())
        }
        return
    }
    val scene = visual.scene?.let(WidgetScenes.ART::get)
    if (scene != null && !compact && !wide) {
        // Today's lesson is done: one scene of the collection fills the widget, without words.
        val side = minOf(size.width, size.height)
        Box(
            modifier = GlanceModifier.fillMaxSize().appWidgetBackground().cornerRadius(20.dp).clickable(action),
            contentAlignment = Alignment.TopCenter,
        ) {
            Image(provider = ImageProvider(scene), contentDescription = copy.message,
                modifier = GlanceModifier.fillMaxSize(), contentScale = ContentScale.Crop)
            Column(modifier = GlanceModifier.fillMaxWidth()) {
                Spacer(GlanceModifier.height(side * SCENE_TOP))
                AndroidRemoteViews(sceneCounterViews(context, copy, side.value),
                    modifier = GlanceModifier.fillMaxWidth().height(side * (SCENE_NUMBER + 0.02f)))
            }
        }
        return
    }
    val frame = GlanceModifier
        .fillMaxSize()
        .appWidgetBackground()
        .background(ImageProvider(palette.background),contentScale=ContentScale.FillBounds)
        .cornerRadius(20.dp)
        .clickable(action)

    // Text and character occupy different cells, never overlapping layers.
    val header = widgetHeaderViews(context,copy,compact,wide,palette)
    if(scene != null) {
        // A strip has no room for the scene behind the words, so it stands beside them.
        Row(modifier=frame,verticalAlignment=Alignment.CenterVertically) {
            AndroidRemoteViews(header,modifier=GlanceModifier.defaultWeight().fillMaxHeight())
            val card = minOf(size.height, size.width * 0.5f) - 12.dp
            Image(provider=ImageProvider(scene),contentDescription=copy.message,
                modifier=GlanceModifier.size(card).cornerRadius(card * 0.19f),contentScale=ContentScale.Crop)
            Spacer(GlanceModifier.width(6.dp))
        }
        return
    }
    val panda=WidgetPandaArt.bitmap(context,access,visual)
    if(compact || wide) {
        Row(modifier=frame,verticalAlignment=Alignment.CenterVertically) {
            AndroidRemoteViews(header,modifier=GlanceModifier.defaultWeight().fillMaxHeight())
            Image(provider=ImageProvider(panda),contentDescription=copy.message,
                modifier=GlanceModifier.width(size.width*0.40f).fillMaxHeight().padding(2.dp),contentScale=ContentScale.Fit)
        }
    } else {
        Column(modifier=frame,horizontalAlignment=Alignment.CenterHorizontally) {
            AndroidRemoteViews(header,modifier=GlanceModifier.fillMaxWidth()
                .height(if(visual.personalPhase==null) 54.dp else 44.dp))
            Image(provider=ImageProvider(panda),contentDescription=copy.message,
                modifier=GlanceModifier.fillMaxWidth()
                    .height(size.height - if(visual.personalPhase==null) 54.dp else 44.dp),contentScale=ContentScale.Fit)
        }
    }

}

class HskAiWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget = HskAiSmartWidget()

    companion object {
        /**
         * Counts widgets that newly landed on a home screen while this process
         * is alive. The install prompt watches it, because some launchers
         * confirm a pin without ever pausing the app.
         */
        internal val placements = MutableStateFlow(0)
    }

    override fun onUpdate(context: Context, appWidgetManager: AppWidgetManager, appWidgetIds: IntArray) {
        HskAiSmartWidget.advanceClock(context)
        val actual = appWidgetManager.getAppWidgetIds(android.content.ComponentName(context, javaClass)).toSet()
        WidgetInstallations.placed(context, appWidgetIds.filter { it in actual }.map(Int::toString))
        WidgetScheduler.schedule(context)
        super.onUpdate(context, appWidgetManager, appWidgetIds)
    }

    override fun onAppWidgetOptionsChanged(context: Context, appWidgetManager: AppWidgetManager,
                                           appWidgetId: Int, newOptions: Bundle) {
        HskAiSmartWidget.advanceClock(context)
        super.onAppWidgetOptionsChanged(context, appWidgetManager, appWidgetId, newOptions)
    }

    override fun onDeleted(context: Context, appWidgetIds: IntArray) {
        WidgetInstallations.removed(context, appWidgetIds.map(Int::toString))
        super.onDeleted(context, appWidgetIds)
    }

    override fun onDisabled(context: Context) {
        // The 2x1/4x2 cards or a following launcher icon still need the refresh.
        if (!WidgetScheduler.followsLearner(context)) WidgetScheduler.cancel(context)
        super.onDisabled(context)
    }
}
