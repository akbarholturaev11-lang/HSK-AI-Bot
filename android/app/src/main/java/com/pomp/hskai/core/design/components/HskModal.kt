package com.pomp.hskai.core.design.components

import android.view.WindowManager
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompSpacing

enum class HskModalTone {
    COURSE,
    FEEDBACK,
    PRO,
    WARNING,
    DESTRUCTIVE,
    SUCCESS,
}

@Composable
private fun modalBadgeColors(tone: HskModalTone): Pair<Color, Color> = when (tone) {
    HskModalTone.COURSE -> PompColors.CinnabarSoft to PompColors.CinnabarInk
    HskModalTone.FEEDBACK -> PompColors.GoldSoft to PompColors.GoldInk
    HskModalTone.PRO -> PompColors.GoldSoft to PompColors.GoldInk
    HskModalTone.WARNING -> PompColors.FlameSoft to PompColors.FlameInk
    HskModalTone.DESTRUCTIVE -> PompColors.CinnabarSoft to PompColors.CinnabarInk
    HskModalTone.SUCCESS -> PompColors.JadeSoft to PompColors.JadeInk
}

/**
 * Shared centered modal container following `hsk-ai-ui` guidelines:
 * - Warm PaperRaised / Paper surface, 24dp radius, subtle 1dp Divider border
 * - Pinned header + independently scrollable body + pinned footer action bar
 * - Inherits parent Context, Configuration, and Density for locale and 200% font-scale fidelity
 */
@Composable
fun HskCenteredModal(
    onDismissRequest: () -> Unit,
    modifier: Modifier = Modifier,
    title: String? = null,
    subtitle: String? = null,
    icon: ImageVector? = null,
    tone: HskModalTone = HskModalTone.COURSE,
    centeredHeader: Boolean = false,
    dismissOnBackPress: Boolean = true,
    dismissOnClickOutside: Boolean = true,
    adjustResize: Boolean = false,
    containerColor: Color = PompColors.PaperRaised,
    borderColor: Color = PompColors.Divider,
    maxWidth: Dp = 388.dp,
    onBackClick: (() -> Unit)? = null,
    backContentDescription: String? = null,
    backEnabled: Boolean = true,
    closeActionLabel: String? = null,
    onCloseClick: (() -> Unit)? = null,
    closeContentDescription: String? = null,
    closeEnabled: Boolean = true,
    headerExtra: (@Composable ColumnScope.() -> Unit)? = null,
    /** With [centeredHeader]: a character in place of the icon. */
    headerArt: (@Composable () -> Unit)? = null,
    footer: (@Composable ColumnScope.() -> Unit)? = null,
    body: (@Composable ColumnScope.() -> Unit)? = null,
) {
    val parentContext = LocalContext.current
    val parentConfiguration = LocalConfiguration.current
    val parentDensity = LocalDensity.current

    Dialog(
        onDismissRequest = onDismissRequest,
        properties = DialogProperties(
            usePlatformDefaultWidth = false,
            decorFitsSystemWindows = !adjustResize,
            dismissOnBackPress = dismissOnBackPress,
            dismissOnClickOutside = dismissOnClickOutside,
        ),
    ) {
        CompositionLocalProvider(
            LocalContext provides parentContext,
            LocalConfiguration provides parentConfiguration,
            LocalDensity provides parentDensity,
        ) {
            if (adjustResize) {
                val dialogView = LocalView.current
                DisposableEffect(dialogView) {
                    val window = (dialogView.parent as? DialogWindowProvider)?.window
                    window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
                    onDispose { }
                }
            }
            val rootModifier = if (adjustResize) {
                Modifier
                    .fillMaxSize()
                    .statusBarsPadding()
                    .navigationBarsPadding()
                    .imePadding()
            } else {
                Modifier
                    .fillMaxSize()
                    .padding(vertical = PompSpacing.Large)
            }

            BoxWithConstraints(
                modifier = rootModifier,
                contentAlignment = Alignment.Center,
            ) {
                val scrollState = rememberScrollState()
                Surface(
                    modifier = modifier
                        .padding(horizontal = PompSpacing.Large)
                        .widthIn(max = maxWidth)
                        .fillMaxWidth()
                        .heightIn(max = maxHeight * 0.92f),
                    shape = RoundedCornerShape(24.dp),
                    color = containerColor,
                    border = BorderStroke(1.dp, borderColor),
                    shadowElevation = 18.dp,
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        if (icon != null || title != null || subtitle != null || headerExtra != null || onCloseClick != null || onBackClick != null) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(
                                        start = 20.dp,
                                        end = if (onCloseClick != null && !centeredHeader) 12.dp else 20.dp,
                                        top = 20.dp,
                                        bottom = if (body == null && footer == null) 20.dp else 12.dp,
                                    ),
                                horizontalAlignment = if (centeredHeader) Alignment.CenterHorizontally else Alignment.Start,
                            ) {
                                if (centeredHeader) {
                                    if (icon != null || headerArt != null || onCloseClick != null) {
                                        Box(modifier = Modifier.fillMaxWidth()) {
                                            if (headerArt != null) {
                                                Box(Modifier.align(Alignment.Center)) { headerArt() }
                                            } else if (icon != null) {
                                                HskModalBadge(
                                                    icon = icon,
                                                    tone = tone,
                                                    modifier = Modifier.align(Alignment.Center),
                                                )
                                            }
                                            if (onCloseClick != null) {
                                                IconButton(
                                                    onClick = onCloseClick,
                                                    enabled = closeEnabled,
                                                    modifier = Modifier
                                                        .align(Alignment.TopEnd)
                                                        .size(40.dp),
                                                ) {
                                                    Icon(
                                                        imageVector = Icons.Filled.Close,
                                                        contentDescription = closeContentDescription,
                                                        tint = if (closeEnabled) PompColors.InkSecondary else PompColors.InkDisabled,
                                                    )
                                                }
                                            }
                                        }
                                        if (title != null) {
                                            Spacer(Modifier.height(PompSpacing.Medium))
                                        }
                                    }
                                    if (title != null) {
                                        Text(
                                            text = title,
                                            style = MaterialTheme.typography.titleLarge.copy(
                                                fontWeight = FontWeight.Bold,
                                                lineHeight = 26.sp,
                                            ),
                                            color = PompColors.Ink,
                                            textAlign = TextAlign.Center,
                                            modifier = Modifier.fillMaxWidth(),
                                        )
                                    }
                                } else {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
                                    ) {
                                        if (onBackClick != null) {
                                            Surface(
                                                onClick = onBackClick,
                                                enabled = backEnabled,
                                                shape = RoundedCornerShape(14.dp),
                                                color = PompColors.Paper,
                                                border = BorderStroke(1.dp, PompColors.Divider),
                                                modifier = Modifier.size(44.dp),
                                            ) {
                                                Box(contentAlignment = Alignment.Center) {
                                                    Icon(
                                                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                                                        contentDescription = backContentDescription,
                                                        tint = if (backEnabled) PompColors.Ink else PompColors.InkDisabled,
                                                        modifier = Modifier.size(20.dp),
                                                    )
                                                }
                                            }
                                        } else if (icon != null) {
                                            HskModalBadge(icon = icon, tone = tone)
                                        }
                                        if (title != null) {
                                            Text(
                                                text = title,
                                                style = MaterialTheme.typography.titleLarge.copy(
                                                    fontWeight = FontWeight.Bold,
                                                    lineHeight = 26.sp,
                                                ),
                                                color = PompColors.Ink,
                                                modifier = Modifier.weight(1f),
                                            )
                                        } else {
                                            Spacer(Modifier.weight(1f))
                                        }
                                        if (onCloseClick != null) {
                                            if (!closeActionLabel.isNullOrBlank()) {
                                                TextButton(
                                                    onClick = onCloseClick,
                                                    enabled = closeEnabled,
                                                    modifier = Modifier.defaultMinSize(minHeight = 48.dp),
                                                ) {
                                                    Text(
                                                        text = closeActionLabel,
                                                        style = MaterialTheme.typography.labelLarge,
                                                        color = if (closeEnabled) PompColors.InkSecondary else PompColors.InkDisabled,
                                                    )
                                                }
                                            } else {
                                                IconButton(
                                                    onClick = onCloseClick,
                                                    enabled = closeEnabled,
                                                    modifier = Modifier.size(44.dp),
                                                ) {
                                                    Icon(
                                                        imageVector = Icons.Filled.Close,
                                                        contentDescription = closeContentDescription,
                                                        tint = if (closeEnabled) PompColors.InkSecondary else PompColors.InkDisabled,
                                                    )
                                                }
                                            }
                                        }
                                    }
                                }

                                if (!subtitle.isNullOrBlank()) {
                                    Spacer(Modifier.height(PompSpacing.Small))
                                    Text(
                                        text = subtitle,
                                        style = MaterialTheme.typography.bodyMedium.copy(lineHeight = 21.sp),
                                        color = PompColors.InkSecondary,
                                        textAlign = if (centeredHeader) TextAlign.Center else TextAlign.Start,
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }

                                if (headerExtra != null) {
                                    Spacer(Modifier.height(PompSpacing.Medium))
                                    headerExtra()
                                }
                            }
                        }

                        if (body != null) {
                            Column(
                                modifier = Modifier
                                    .weight(1f, fill = false)
                                    .fillMaxWidth()
                                    .verticalScroll(scrollState)
                                    .padding(
                                        start = 20.dp,
                                        end = 20.dp,
                                        top = if (title == null && icon == null && headerExtra == null) 20.dp else 4.dp,
                                        bottom = if (footer == null) 20.dp else 16.dp,
                                    ),
                                verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                                content = body,
                            )
                        }

                        if (footer != null) {
                            if (body != null && (scrollState.canScrollForward || scrollState.canScrollBackward)) {
                                HorizontalDivider(color = borderColor)
                            }
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(
                                        start = 20.dp,
                                        end = 20.dp,
                                        top = if (body == null) 8.dp else 12.dp,
                                        bottom = 20.dp,
                                    ),
                                verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                                content = footer,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun HskModalBadge(
    icon: ImageVector,
    tone: HskModalTone,
    modifier: Modifier = Modifier,
) {
    val (bg, fg) = modalBadgeColors(tone)
    Box(
        modifier = modifier
            .size(44.dp)
            .clip(RoundedCornerShape(14.dp))
            .background(bg)
            .border(1.dp, fg.copy(alpha = 0.16f), RoundedCornerShape(14.dp)),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = fg,
            modifier = Modifier.size(22.dp),
        )
    }
}

@Composable
fun HskModalRewardPill(
    text: String,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        color = PompColors.GoldSoft,
        border = BorderStroke(1.dp, PompColors.Gold.copy(alpha = 0.36f)),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(8.dp)
                    .clip(CircleShape)
                    .background(PompColors.Gold),
            )
            Text(
                text = text,
                style = MaterialTheme.typography.bodyMedium.copy(
                    fontSize = 13.sp,
                    lineHeight = 18.sp,
                    fontWeight = FontWeight.SemiBold,
                ),
                color = PompColors.GoldInk,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

@Composable
fun HskModalStepDots(
    currentStep: Int,
    totalSteps: Int,
    modifier: Modifier = Modifier,
) {
    if (totalSteps <= 1) return
    Row(
        modifier = modifier,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        for (index in 0 until totalSteps) {
            val active = index == currentStep
            val passed = index < currentStep
            Box(
                modifier = Modifier
                    .height(6.dp)
                    .width(if (active) 20.dp else 6.dp)
                    .clip(PompShapes.Pill)
                    .background(
                        when {
                            active -> PompColors.Cinnabar
                            passed -> PompColors.Cinnabar.copy(alpha = 0.42f)
                            else -> PompColors.Divider
                        },
                    ),
            )
        }
    }
}

/**
 * Full-width, left-aligned selectable option card for feedback and picker modals.
 * Keeps [label] in a single [Text] node so accessibility & Compose text matchers stay exact.
 */
@Composable
fun HskModalOptionCard(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    selected: Boolean = false,
    enabled: Boolean = true,
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed && enabled) 0.988f else 1f,
        animationSpec = spring(stiffness = 700f, dampingRatio = 0.84f),
        label = "modal-option-scale",
    )

    val bg = when {
        selected -> PompColors.CinnabarSoft
        pressed && enabled -> PompColors.CardSurface
        else -> PompColors.Paper
    }
    val borderStroke = BorderStroke(
        width = if (selected) 1.5.dp else 1.dp,
        color = if (selected) PompColors.Cinnabar else PompColors.Divider,
    )

    Surface(
        onClick = onClick,
        enabled = enabled,
        interactionSource = interaction,
        shape = RoundedCornerShape(14.dp),
        color = bg,
        border = borderStroke,
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 52.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            },
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 13.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodyLarge.copy(
                    fontSize = 15.sp,
                    lineHeight = 21.sp,
                    fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                ),
                color = when {
                    !enabled -> PompColors.InkDisabled
                    selected -> PompColors.CinnabarInk
                    else -> PompColors.Ink
                },
                textAlign = TextAlign.Start,
                modifier = Modifier.weight(1f),
            )
            Box(
                modifier = Modifier
                    .size(18.dp)
                    .clip(CircleShape)
                    .background(if (selected) PompColors.Cinnabar else Color.Transparent)
                    .border(
                        width = if (selected) 0.dp else 1.5.dp,
                        color = if (selected) Color.Transparent else PompColors.InkDisabled.copy(alpha = 0.55f),
                        shape = CircleShape,
                    ),
                contentAlignment = Alignment.Center,
            ) {
                if (selected) {
                    Box(
                        modifier = Modifier
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(PompColors.PaperRaised),
                    )
                }
            }
        }
    }
}

@Composable
fun HskModalPrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
    containerColor: Color = PompColors.Cinnabar,
    contentColor: Color = PompColors.OnCinnabar,
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed && enabled && !loading) 0.985f else 1f,
        animationSpec = spring(stiffness = 700f, dampingRatio = 0.82f),
        label = "modal-primary-scale",
    )

    Surface(
        onClick = onClick,
        enabled = enabled && !loading,
        interactionSource = interaction,
        shape = RoundedCornerShape(14.dp),
        color = if (enabled) containerColor else PompColors.Divider,
        contentColor = if (enabled) contentColor else PompColors.InkDisabled,
        shadowElevation = if (enabled && !pressed) 4.dp else 0.dp,
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 52.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            },
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 20.dp, vertical = 14.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (loading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = if (enabled) contentColor else PompColors.InkDisabled,
                )
            } else {
                Text(
                    text = text,
                    style = MaterialTheme.typography.labelLarge.copy(
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                    ),
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
fun HskModalDestructiveButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed && enabled && !loading) 0.985f else 1f,
        animationSpec = spring(stiffness = 700f, dampingRatio = 0.82f),
        label = "modal-destructive-scale",
    )

    Surface(
        onClick = onClick,
        enabled = enabled && !loading,
        interactionSource = interaction,
        shape = RoundedCornerShape(14.dp),
        color = if (enabled) PompColors.CinnabarSoft else PompColors.Divider.copy(alpha = 0.55f),
        contentColor = if (enabled) PompColors.CinnabarInk else PompColors.InkDisabled,
        border = BorderStroke(
            1.dp,
            if (enabled) PompColors.Cinnabar.copy(alpha = 0.42f) else PompColors.Divider,
        ),
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 52.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            },
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 20.dp, vertical = 14.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (loading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = PompColors.CinnabarInk,
                )
            } else {
                Text(
                    text = text,
                    style = MaterialTheme.typography.labelLarge.copy(
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                    ),
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
fun HskModalSecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Surface(
        onClick = onClick,
        enabled = enabled,
        shape = RoundedCornerShape(14.dp),
        color = PompColors.Paper,
        contentColor = if (enabled) PompColors.Ink else PompColors.InkDisabled,
        border = BorderStroke(1.dp, PompColors.Divider),
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 48.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = text,
                style = MaterialTheme.typography.labelLarge.copy(
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                ),
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
fun HskModalTertiaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    TextButton(
        onClick = onClick,
        enabled = enabled,
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 48.dp),
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelLarge.copy(
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
            ),
            color = if (enabled) PompColors.InkSecondary else PompColors.InkDisabled,
            textAlign = TextAlign.Center,
        )
    }
}
