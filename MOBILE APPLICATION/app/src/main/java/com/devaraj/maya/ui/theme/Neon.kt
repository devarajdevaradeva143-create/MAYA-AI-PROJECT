package com.devaraj.maya.ui.theme

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextFieldColors
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.Shadow
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** True when the active colour scheme uses the dark neon palette. */
@Composable
fun isNeonDark(): Boolean = MaterialTheme.colorScheme.background.luminance() < 0.5f

/** Neon glow shadow for headings and brand text. */
@Composable
fun neonShadow(
    color: Color = MaterialTheme.colorScheme.primary,
    alpha: Float = 0.65f,
    radius: Float = 18f,
): Shadow = Shadow(color = color.copy(alpha = alpha), blurRadius = radius)

/** Thin light-blue glass border brush used on cards, pills and bars. */
@Composable
fun glassBorderBrush(dark: Boolean = isNeonDark()): Brush = Brush.verticalGradient(
    colors = if (dark) {
        listOf(
            MaterialTheme.colorScheme.primary.copy(alpha = 0.55f),
            MaterialTheme.colorScheme.primary.copy(alpha = 0.12f),
        )
    } else {
        listOf(
            MaterialTheme.colorScheme.primary.copy(alpha = 0.32f),
            MaterialTheme.colorScheme.primary.copy(alpha = 0.08f),
        )
    },
)

/**
 * Immersive navy background with soft neon glows (blue → cyan), matching the
 * MAYA AI mobile mockup. In light mode it becomes a clean blue-white wash.
 */
@Composable
fun NeonBackground(
    modifier: Modifier = Modifier,
    content: @Composable BoxScope.() -> Unit,
) {
    val dark = isNeonDark()
    val base = MaterialTheme.colorScheme.background
    val gradient = if (dark) {
        Brush.verticalGradient(listOf(Color(0xFF0A1A36), base, Color(0xFF030812)))
    } else {
        Brush.verticalGradient(listOf(Color(0xFFE7F1FF), base, Color(0xFFF7FAFF)))
    }
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(gradient)
            .drawBehind {
                if (dark) {
                    // Top-right cyan-blue halo.
                    val topRight = Offset(size.width * 0.88f, size.height * 0.06f)
                    val topRightRadius = size.width * 0.95f
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(Color(0x55389BFF), Color(0x1F22D3EE), Color.Transparent),
                            center = topRight,
                            radius = topRightRadius,
                        ),
                        radius = topRightRadius,
                        center = topRight,
                    )
                    // Mid-left deep blue halo.
                    val midLeft = Offset(size.width * 0.12f, size.height * 0.42f)
                    val midLeftRadius = size.width * 0.9f
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(Color(0x402563EB), Color.Transparent),
                            center = midLeft,
                            radius = midLeftRadius,
                        ),
                        radius = midLeftRadius,
                        center = midLeft,
                    )
                    // Bottom-right cyan glow.
                    val bottomRight = Offset(size.width * 0.9f, size.height * 0.95f)
                    val bottomRightRadius = size.width * 0.8f
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(Color(0x3022D3EE), Color.Transparent),
                            center = bottomRight,
                            radius = bottomRightRadius,
                        ),
                        radius = bottomRightRadius,
                        center = bottomRight,
                    )
                } else {
                    val topRight = Offset(size.width * 0.9f, size.height * 0.05f)
                    val radius = size.width * 0.9f
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(Color(0x222E86E0), Color.Transparent),
                            center = topRight,
                            radius = radius,
                        ),
                        radius = radius,
                        center = topRight,
                    )
                }
            },
        content = content,
    )
}

/**
 * Translucent glass card with a soft blue gradient border — the building block
 * for every surface in the neon redesign.
 */
@Composable
fun GlassCard(
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(24.dp),
    contentPadding: PaddingValues = PaddingValues(16.dp),
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val dark = isNeonDark()
    val fill = if (dark) MayaGlassDark else MaterialTheme.colorScheme.surface.copy(alpha = 0.94f)
    val base = modifier
        .fillMaxWidth()
        .clip(shape)
        .background(fill, shape)
        .border(1.dp, glassBorderBrush(dark), shape)
    Column(
        modifier = (if (onClick != null) base.clickable(onClick = onClick) else base)
            .padding(contentPadding),
        content = content,
    )
}

/** Nested lighter glass panel used inside cards (status blocks, sub-sections). */
@Composable
fun GlassPanel(
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(18.dp),
    contentPadding: PaddingValues = PaddingValues(14.dp),
    content: @Composable ColumnScope.() -> Unit,
) {
    val dark = isNeonDark()
    val fill = if (dark) {
        Color(0x9915305C)
    } else {
        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f)
    }
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(fill, shape)
            .border(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.20f else 0.16f), shape)
            .padding(contentPadding),
        content = content,
    )
}

/** Circular glass icon button (used for quick actions and voice controls). */
@Composable
fun NeonIconCircle(
    icon: ImageVector,
    contentDescription: String?,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
    size: Dp = 54.dp,
) {
    val dark = isNeonDark()
    val fill = when {
        active -> MaterialTheme.colorScheme.primary.copy(alpha = 0.24f)
        dark -> MayaGlassDark
        else -> MaterialTheme.colorScheme.surface
    }
    val borderColor = when {
        active -> MaterialTheme.colorScheme.primary.copy(alpha = 0.9f)
        else -> MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.34f else 0.22f)
    }
    Box(
        modifier = modifier
            .size(size)
            .clip(CircleShape)
            .background(fill, CircleShape)
            .border(1.dp, borderColor, CircleShape)
            .clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.size(size * 0.44f),
        )
    }
}

/** Consistent page header: small accent eyebrow, bold title, muted subtitle. */
@Composable
fun NeonPageHeader(
    eyebrow: String,
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
) {
    Column(modifier = modifier.fillMaxWidth()) {
        Text(
            text = eyebrow.uppercase(),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.primary,
            fontWeight = FontWeight.Bold,
            letterSpacing = 1.6.sp,
        )
        Spacer(Modifier.height(4.dp))
        Text(
            text = title,
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
        )
        if (subtitle != null) {
            Spacer(Modifier.height(4.dp))
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

/** Small pill status badge with a coloured dot. */
@Composable
fun NeonBadge(
    text: String,
    modifier: Modifier = Modifier,
    color: Color = MaterialTheme.colorScheme.primary,
    showDot: Boolean = true,
) {
    val shape = RoundedCornerShape(50)
    val dark = isNeonDark()
    Row(
        modifier = modifier
            .clip(shape)
            .background(color.copy(alpha = if (dark) 0.16f else 0.12f), shape)
            .border(1.dp, color.copy(alpha = 0.40f), shape)
            .padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (showDot) {
            Box(
                modifier = Modifier
                    .size(6.dp)
                    .background(color, CircleShape),
            )
            Spacer(Modifier.width(6.dp))
        }
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            color = color,
        )
    }
}

/** Neon pill chip / tab — selected state glows cyan, unselected stays glassy. */
@Composable
fun NeonPill(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    leadingIcon: ImageVector? = null,
) {
    val dark = isNeonDark()
    val shape = RoundedCornerShape(50)
    val primary = MaterialTheme.colorScheme.primary
    val container = if (selected) {
        primary.copy(alpha = if (dark) 0.22f else 0.12f)
    } else {
        MaterialTheme.colorScheme.surface.copy(alpha = if (dark) 0.45f else 0.8f)
    }
    val content = when {
        !enabled -> MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f)
        selected -> primary
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    val borderColor = when {
        selected -> primary.copy(alpha = if (dark) 0.75f else 0.6f)
        else -> MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)
    }
    Row(
        modifier = modifier
            .clip(shape)
            .background(container, shape)
            .border(1.dp, borderColor, shape)
            .clickable(enabled = enabled, role = Role.Tab, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = androidx.compose.foundation.layout.Arrangement.Center,
    ) {
        if (leadingIcon != null) {
            Icon(
                imageVector = leadingIcon,
                contentDescription = null,
                tint = content,
                modifier = Modifier.size(15.dp),
            )
            Spacer(Modifier.width(6.dp))
        }
        Text(
            text = text,
            style = MaterialTheme.typography.labelLarge,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
            color = content,
            maxLines = 1,
            textAlign = TextAlign.Center,
        )
    }
}

/** Primary glowing gradient button (cyan → blue). */
@Composable
fun NeonPrimaryButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    contentPadding: PaddingValues = PaddingValues(horizontal = 22.dp, vertical = 13.dp),
    content: @Composable RowScope.() -> Unit,
) {
    val shape = RoundedCornerShape(50)
    val dark = isNeonDark()
    val brush = if (enabled) {
        if (dark) {
            Brush.horizontalGradient(listOf(Color(0xFF38BDF8), Color(0xFF4F7CFF), Color(0xFF22D3EE)))
        } else {
            Brush.horizontalGradient(
                listOf(MaterialTheme.colorScheme.primary, Color(0xFF3B82F6)),
            )
        }
    } else {
        Brush.horizontalGradient(
            listOf(MaterialTheme.colorScheme.surfaceVariant, MaterialTheme.colorScheme.surfaceVariant),
        )
    }
    Button(
        onClick = onClick,
        enabled = enabled,
        shape = shape,
        colors = ButtonDefaults.buttonColors(
            containerColor = Color.Transparent,
            contentColor = if (dark) Color(0xFF03152B) else Color.White,
            disabledContainerColor = Color.Transparent,
            disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f),
        ),
        contentPadding = contentPadding,
        modifier = modifier.background(brush = brush, shape = shape),
        content = content,
    )
}

/** Secondary glass pill button with a cyan outline. */
@Composable
fun NeonSecondaryButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    tint: Color = MaterialTheme.colorScheme.primary,
    contentPadding: PaddingValues = PaddingValues(horizontal = 22.dp, vertical = 12.dp),
    content: @Composable RowScope.() -> Unit,
) {
    val shape = RoundedCornerShape(50)
    val dark = isNeonDark()
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        shape = shape,
        border = BorderStroke(
            width = 1.dp,
            color = tint.copy(
                alpha = if (!enabled) 0.22f else if (dark) 0.55f else 0.45f,
            ),
        ),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = MaterialTheme.colorScheme.surface.copy(alpha = if (dark) 0.35f else 0.7f),
            contentColor = tint,
            disabledContainerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.2f),
            disabledContentColor = tint.copy(alpha = 0.4f),
        ),
        contentPadding = contentPadding,
        modifier = modifier,
        content = content,
    )
}

/** Toggle row with a title + description and a trailing switch. */
@Composable
fun NeonToggleRow(
    title: String,
    subtitle: String?,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .toggleable(
                value = checked,
                enabled = enabled,
                role = Role.Switch,
                onValueChange = onCheckedChange,
            )
            .padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .padding(end = 12.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface.copy(alpha = if (enabled) 1f else 0.45f),
            )
            if (subtitle != null) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(
                        alpha = if (enabled) 1f else 0.55f,
                    ),
                    modifier = Modifier.padding(top = 1.dp),
                )
            }
        }
        Switch(
            checked = checked,
            onCheckedChange = null,
            enabled = enabled,
        )
    }
}

/** Glassy rounded text field colours shared by every screen. */
@Composable
fun neonTextFieldColors(): TextFieldColors {
    val dark = isNeonDark()
    val primary = MaterialTheme.colorScheme.primary
    return OutlinedTextFieldDefaults.colors(
        focusedTextColor = MaterialTheme.colorScheme.onSurface,
        unfocusedTextColor = MaterialTheme.colorScheme.onSurface,
        disabledTextColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.45f),
        focusedContainerColor = MaterialTheme.colorScheme.surface.copy(alpha = if (dark) 0.62f else 0.88f),
        unfocusedContainerColor = MaterialTheme.colorScheme.surface.copy(alpha = if (dark) 0.46f else 0.80f),
        disabledContainerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.28f),
        cursorColor = primary,
        focusedBorderColor = primary,
        unfocusedBorderColor = primary.copy(alpha = if (dark) 0.26f else 0.24f),
        disabledBorderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.40f),
        focusedLabelColor = primary,
        unfocusedLabelColor = MaterialTheme.colorScheme.onSurfaceVariant,
        disabledLabelColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.45f),
        focusedPlaceholderColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
        unfocusedPlaceholderColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
        focusedLeadingIconColor = primary,
        unfocusedLeadingIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
        focusedTrailingIconColor = primary,
        unfocusedTrailingIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
        focusedPrefixColor = MaterialTheme.colorScheme.onSurfaceVariant,
        unfocusedPrefixColor = MaterialTheme.colorScheme.onSurfaceVariant,
        focusedSuffixColor = MaterialTheme.colorScheme.onSurfaceVariant,
        unfocusedSuffixColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** Glass-styled confirm/info dialog. */
@Composable
fun NeonAlertDialog(
    onDismissRequest: () -> Unit,
    title: @Composable () -> Unit,
    text: @Composable () -> Unit,
    confirmButton: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    dismissButton: (@Composable () -> Unit)? = null,
) {
    AlertDialog(
        onDismissRequest = onDismissRequest,
        confirmButton = confirmButton,
        modifier = modifier,
        dismissButton = dismissButton,
        title = title,
        text = text,
        shape = RoundedCornerShape(26.dp),
        containerColor = if (isNeonDark()) {
            Color(0xFF0E2142)
        } else {
            MaterialTheme.colorScheme.surface
        },
        tonalElevation = 0.dp,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}
