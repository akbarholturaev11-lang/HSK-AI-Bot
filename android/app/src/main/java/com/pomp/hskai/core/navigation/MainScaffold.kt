package com.pomp.hskai.core.navigation

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.background
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.EmojiEvents
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Style
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.diagnostics.DiagFeature
import com.pomp.hskai.core.diagnostics.DiagnosticContext
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.feature.update.AppUpdateBanner

enum class MainTab(val labelRes: Int, val icon: ImageVector) {
    COURSE(R.string.hsk_common_navigation_course, Icons.Filled.Map),
    PRACTICE(R.string.hsk_common_navigation_practice, Icons.Filled.Style),
    VOICE(R.string.nav_ai, Icons.Filled.Mic),
    RATING(R.string.hsk_common_navigation_rating, Icons.Filled.EmojiEvents),
    PROFILE(R.string.hsk_common_navigation_profile, Icons.Filled.Person),
    ;

    val isCentre: Boolean get() = this == VOICE

    companion object {
        val visible: List<MainTab> get() = entries
    }
}

/** The monitoring feature a crash on this tab belongs to. */
internal val MainTab.diagnosticFeature: DiagFeature
    get() = when (this) {
        MainTab.COURSE -> DiagFeature.LESSONS
        MainTab.PRACTICE -> DiagFeature.PRACTICE
        MainTab.VOICE -> DiagFeature.VOICE_PRACTICE
        MainTab.RATING -> DiagFeature.LEARNING_REWARDS
        MainTab.PROFILE -> DiagFeature.APP_SHELL
    }

fun AppDestination.toTab(): MainTab? = when (this) {
    AppDestination.Today,
    AppDestination.Course,
    AppDestination.CurrentLesson,
    is AppDestination.Lesson,
    -> MainTab.COURSE

    AppDestination.Profile, AppDestination.Subscription, AppDestination.WidgetSetup,
    AppDestination.Update -> MainTab.PROFILE
    AppDestination.Rating, is AppDestination.Friend -> MainTab.RATING
    AppDestination.Voice -> MainTab.VOICE
    is AppDestination.Practice -> MainTab.PRACTICE
}

/** The pill itself, without the margin it floats in. */
private val NAV_PILL_HEIGHT = 82.dp

/** The gap the pill keeps from the screen edge and from the content under it. */
private val NAV_PILL_MARGIN = 8.dp

/** NXT-022: tab colour change, matching the web bottom bar's 150 ms. */
private const val NAV_TAB_COLOUR_MS = 150

/**
 * What the floating tab bar covers at the bottom of a main screen, above the
 * system gesture area.
 *
 * Exported because the assistant button floats outside the scaffold and still
 * has to stay off the bar.
 */
val MainBottomBarHeight: Dp = NAV_PILL_HEIGHT + NAV_PILL_MARGIN * 2

/**
 * How much room a main screen leaves free at its bottom edge.
 *
 * The tab bar is drawn *over* the content — that is what makes the glass read
 * as glass, since translucency needs something behind it. The price is that a
 * scrolling screen has to add this to its own bottom padding, or its last card
 * can never be scrolled clear of the bar.
 *
 * It already contains the system gesture inset, so a screen adds this instead
 * of `navigationBarsPadding()`, not on top of it.
 */
val LocalMainBottomInset = compositionLocalOf { 0.dp }

@Composable
fun MainScaffold(
    selectedTab: MainTab = MainTab.COURSE,
    onTabSelected: (MainTab) -> Unit,
    /**
     * Calls, practice attempts and completion scenes use the whole surface.
     * Their own exit action restores the section navigation.
     */
    bottomBarVisible: Boolean = true,
    /**
     * A strip under the status bar, above every tab — the offline notice.
     * The tab is laid out below it, not under it, so nothing is covered.
     */
    topNotice: (@Composable () -> Unit)? = null,
    /**
     * A coloured band that is the top of the screen itself: it draws the
     * status bar's place too, and the tab starts right under it.
     */
    topBand: (@Composable () -> Unit)? = null,
    /**
     * An ending has its own colour at the very top: it draws the status bar's
     * place too, and leaves room for the clock itself.
     */
    underStatusBar: Boolean = false,
    content: @Composable (MainTab, Modifier) -> Unit,
) {
    val tabs = remember { MainTab.visible }
    // The crash record names the feature in front, never the screen's content.
    SideEffect { DiagnosticContext.feature = selectedTab.diagnosticFeature }
    val density = LocalDensity.current
    val gestureInset = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()

    // The bar floats, so no layout hands out its height — it is measured. The
    // update banner sits above the pill and only exists in the direct build
    // two releases behind, so the measurement is the only honest source.
    var measuredBar by remember { mutableStateOf(0.dp) }
    val bottomInset = if (bottomBarVisible) {
        maxOf(measuredBar, MainBottomBarHeight + gestureInset)
    } else {
        gestureInset
    }

    Surface(modifier = Modifier.fillMaxSize(), color = PompColors.Paper) {
        Box(Modifier.fillMaxSize()) {
            CompositionLocalProvider(LocalMainBottomInset provides bottomInset) {
                // One layout with or without the notice, so the tab underneath
                // keeps its state (scroll, open lists) when the notice comes
                // and goes.
                Column(Modifier.fillMaxSize()) {
                    topBand?.invoke()
                    Column(
                        Modifier.fillMaxWidth().weight(1f).then(
                            when {
                                topBand != null -> Modifier.consumeWindowInsets(WindowInsets.statusBars)
                                underStatusBar && topNotice == null -> Modifier
                                else -> Modifier.statusBarsPadding()
                            },
                        ),
                    ) {
                        topNotice?.invoke()
                        content(selectedTab, Modifier.fillMaxWidth().weight(1f))
                    }
                }
            }

            if (bottomBarVisible) {
                Column(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .onSizeChanged { size ->
                            measuredBar = with(density) { size.height.toDp() }
                        },
                ) {
                    // An install two releases behind is told so here: above the
                    // tabs, on every main screen, and never inside a lesson. It
                    // takes the pill's own margin so the two read as one block.
                    // The direct channel draws it; the Play build draws nothing.
                    AppUpdateBanner(modifier = Modifier.padding(horizontal = 12.dp))
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .navigationBarsPadding()
                            .padding(horizontal = 12.dp, vertical = NAV_PILL_MARGIN),
                    ) {
                        HskGlassSurface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = PompShapes.Large,
                            shadowElevation = 4.dp,
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(NAV_PILL_HEIGHT)
                                    .padding(horizontal = 6.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceEvenly,
                            ) {
                                tabs.forEach { tab ->
                                    NavItem(
                                        tab = tab,
                                        selected = selectedTab == tab,
                                        onClick = { onTabSelected(tab) },
                                        modifier = Modifier.weight(1f),
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NavItem(
    tab: MainTab,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val label = stringResource(tab.labelRes)
    // NXT-022: the chosen tab changes colour over a short tween, the same
    // 150 ms the web bottom bar uses, instead of snapping. A new tap simply
    // retargets it, and Compose runs it instantly when the system animator
    // scale is 0 (reduced motion).
    val tint by animateColorAsState(
        targetValue = if (selected) PompColors.Cinnabar else PompColors.InkSecondary,
        animationSpec = tween(NAV_TAB_COLOUR_MS),
        label = "nav-tab-tint",
    )
    val labelTint by animateColorAsState(
        targetValue = if (selected) PompColors.CinnabarInk else PompColors.InkSecondary,
        animationSpec = tween(NAV_TAB_COLOUR_MS),
        label = "nav-tab-label",
    )
    val itemShape = PompShapes.Medium
    val selectedBackground by animateColorAsState(
        targetValue = if (selected && !tab.isCentre) {
            PompColors.CinnabarSoft.copy(alpha = if (PompColors.IsDark) 0.72f else 0.78f)
        } else {
            PompColors.CinnabarSoft.copy(alpha = 0f)
        },
        animationSpec = tween(NAV_TAB_COLOUR_MS),
        label = "nav-tab-background",
    )
    // The centre button dips while held, like `.nav .center:active .fab`.
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val centreScale by animateFloatAsState(
        targetValue = if (pressed && tab.isCentre) 0.94f else 1f,
        animationSpec = spring(stiffness = 700f, dampingRatio = 0.82f),
        label = "nav-centre-scale",
    )

    Column(
        modifier = modifier
            .then(if (tab.isCentre) Modifier.offset(y = (-2).dp) else Modifier)
            .padding(horizontal = 2.dp)
            .clip(itemShape)
            .background(selectedBackground)
            .selectable(
                selected = selected,
                interactionSource = interaction,
                indication = LocalIndication.current,
                role = Role.Tab,
                onClick = onClick,
            )
            .padding(vertical = if (tab.isCentre) 0.dp else 7.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (tab.isCentre) {
            Surface(
                modifier = Modifier
                    .size(48.dp)
                    .graphicsLayer {
                        scaleX = centreScale
                        scaleY = centreScale
                    },
                shape = CircleShape,
                color = PompColors.Cinnabar,
                border = BorderStroke(1.dp, PompColors.PaperRaised),
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(
                        imageVector = tab.icon,
                        contentDescription = null,
                        tint = PompColors.OnCinnabar,
                        modifier = Modifier.size(22.dp),
                    )
                }
            }
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                fontSize = 11.sp,
                color = PompColors.CinnabarInk,
                maxLines = 1,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 1.dp),
            )
        } else {
            Icon(
                imageVector = tab.icon,
                contentDescription = null,
                tint = tint,
                modifier = Modifier.size(21.dp),
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                fontSize = 11.sp,
                color = labelTint,
                maxLines = 1,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 3.dp),
            )
        }
    }
}
