package com.pomp.hskai.widget

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.FullScreenDialogInsets
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.data.api.WidgetLooksDto

/**
 * ALR-22: after a streak day, the look it unlocked for the home-screen widget.
 *
 * Owner reference 2026-12-15: the new look large, then a carousel of every
 * unlockable look (unlocked in colour, locked in grey) and one Continue
 * button. The count is the server's; the look shown large is the one the
 * widget now draws ([WidgetArt.newestLook], [WidgetVisualResolver.lookFor]).
 */
internal object WidgetLookUnlockPlan {
    /** The server's offer is drawn only when it matches the widget's own catalog. */
    fun valid(looks: WidgetLooksDto?): Boolean =
        looks != null && looks.momentKey?.matches(Regex("widget-look:\\d{4}-\\d{2}-\\d{2}")) == true &&
            looks.total == WidgetArt.UNLOCK_ORDER.size && looks.unlocked in 1..looks.total
}

@Composable
internal fun WidgetLookUnlockScreen(
    looks: WidgetLooksDto,
    report: (action: String) -> Unit,
    onDone: () -> Unit,
) {
    val context = LocalContext.current
    val catalog = WidgetArt.unlockLooks()
    val unlocked = looks.unlocked.coerceIn(0, catalog.size)
    val newestIndex = (unlocked - 1).coerceAtLeast(0)
    val newest = catalog[newestIndex]
    val list = rememberLazyListState(initialFirstVisibleItemIndex = (newestIndex - 1).coerceAtLeast(0))
    LaunchedEffect(looks.momentKey) { report("shown") }

    androidx.compose.ui.window.Dialog(
        onDismissRequest = {},
        properties = androidx.compose.ui.window.DialogProperties(
            dismissOnBackPress = false,
            dismissOnClickOutside = false,
            usePlatformDefaultWidth = false,
            decorFitsSystemWindows = false,
        ),
    ) {
        FullScreenDialogInsets()
        Surface(
            color = MaterialTheme.colorScheme.background,
            modifier = Modifier.fillMaxSize().testTag("widget-look-unlock"),
        ) {
            Column(
                modifier = Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()
                    .padding(vertical = 24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Spacer(Modifier.weight(1f))
                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier.size(196.dp).clip(RoundedCornerShape(36.dp)),
                ) {
                    // ALR-28: the look is the one Panda's pose on its state's own scene.
                    Image(
                        bitmap = WidgetPandaArt.scene(context, newest.state).asImageBitmap(),
                        contentDescription = null,
                        contentScale = ContentScale.FillBounds,
                        modifier = Modifier.matchParentSize(),
                    )
                    Image(
                        painter = painterResource(newest.image),
                        contentDescription = stringResource(R.string.widget_look_open),
                        contentScale = ContentScale.Fit,
                        modifier = Modifier.size(168.dp).testTag("widget-look-new"),
                    )
                }
                Spacer(Modifier.height(24.dp))
                Text(
                    text = stringResource(R.string.widget_look_unlocked),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = PompColors.Ink,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(horizontal = 28.dp),
                )
                Spacer(Modifier.height(28.dp))
                LazyRow(
                    state = list,
                    contentPadding = PaddingValues(horizontal = 24.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    modifier = Modifier.fillMaxWidth().testTag("widget-look-carousel"),
                ) {
                    itemsIndexed(catalog) { index, asset ->
                        LookTile(
                            image = asset.image,
                            scene = WidgetPandaArt.scene(context, asset.state, 120, 120).asImageBitmap(),
                            open = index < unlocked,
                            newest = index == newestIndex,
                            modifier = Modifier.testTag("widget-look-$index"),
                        )
                    }
                }
                Spacer(Modifier.weight(1f))
                HskPrimaryButton(
                    text = stringResource(R.string.widget_look_continue),
                    onClick = {
                        report("close")
                        onDone()
                    },
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 24.dp)
                        .testTag("widget-look-continue"),
                )
            }
        }
    }
}

@Composable
private fun LookTile(image: Int, scene: ImageBitmap, open: Boolean, newest: Boolean, modifier: Modifier = Modifier) {
    val description = stringResource(if (open) R.string.widget_look_open else R.string.widget_look_locked)
    val shape = RoundedCornerShape(18.dp)
    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier.size(84.dp).clip(shape)
            .background(if (open) PompColors.Gold.copy(alpha = 0.12f) else PompColors.InkDisabled.copy(alpha = 0.10f))
            .then(if (newest) Modifier.border(BorderStroke(3.dp, PompColors.Gold), shape) else Modifier)
            .semantics { contentDescription = description },
    ) {
        if (open) {
            Image(bitmap = scene, contentDescription = null, contentScale = ContentScale.FillBounds,
                modifier = Modifier.matchParentSize())
        }
        Image(
            painter = painterResource(image),
            contentDescription = null,
            contentScale = ContentScale.Fit,
            // A locked look keeps its shape in grey, so the learner sees what is ahead.
            colorFilter = if (open) null else ColorFilter.colorMatrix(ColorMatrix().apply { setToSaturation(0f) }),
            modifier = Modifier.size(70.dp).alpha(if (open) 1f else 0.4f),
        )
    }
}
