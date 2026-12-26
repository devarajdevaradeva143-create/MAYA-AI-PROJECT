package com.devaraj.maya.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val MayaDarkColors = darkColorScheme(
    primary = MayaPrimary,
    onPrimary = Color(0xFF03152B),
    primaryContainer = Color(0xFF14406B),
    onPrimaryContainer = Color(0xFFD3EEFF),
    inversePrimary = MayaPrimaryLight,
    secondary = MayaSecondary,
    onSecondary = Color(0xFF06122B),
    secondaryContainer = Color(0xFF1B2F5E),
    onSecondaryContainer = Color(0xFFDCE6FF),
    tertiary = MayaAccent,
    onTertiary = Color(0xFF03222B),
    tertiaryContainer = Color(0xFF0E3D4E),
    onTertiaryContainer = Color(0xFFC9F6FF),
    background = MayaBackground,
    onBackground = MayaOnBackground,
    surface = MayaSurface,
    onSurface = MayaOnBackground,
    surfaceVariant = MayaSurfaceHigh,
    onSurfaceVariant = MayaOnSurfaceVariant,
    surfaceTint = MayaPrimary,
    surfaceBright = Color(0xFF1B3A66),
    surfaceDim = Color(0xFF040A15),
    surfaceContainerLowest = Color(0xFF040A15),
    surfaceContainerLow = Color(0xFF081426),
    surfaceContainer = Color(0xFF0C1A33),
    surfaceContainerHigh = Color(0xFF112343),
    surfaceContainerHighest = Color(0xFF162C52),
    inverseSurface = Color(0xFFEAF4FF),
    inverseOnSurface = Color(0xFF0C1A33),
    error = MayaError,
    onError = Color(0xFF2A0707),
    errorContainer = Color(0xFF4B1A1A),
    onErrorContainer = Color(0xFFFFDADA),
    outline = MayaOutline,
    outlineVariant = Color(0xFF1B3157),
    scrim = Color(0xFF02060D),
)

private val MayaLightColors = lightColorScheme(
    primary = MayaPrimaryLight,
    onPrimary = MayaSurfaceLight,
    primaryContainer = Color(0xFFD6E8FF),
    onPrimaryContainer = Color(0xFF07264A),
    inversePrimary = MayaPrimary,
    secondary = MayaSecondaryLight,
    onSecondary = MayaSurfaceLight,
    secondaryContainer = Color(0xFFDCE4FF),
    onSecondaryContainer = Color(0xFF0A1750),
    tertiary = MayaAccentLight,
    onTertiary = MayaSurfaceLight,
    tertiaryContainer = Color(0xFFCDF3FA),
    onTertiaryContainer = Color(0xFF042F3A),
    background = MayaBackgroundLight,
    onBackground = MayaOnBackgroundLight,
    surface = MayaSurfaceLight,
    onSurface = MayaOnBackgroundLight,
    surfaceVariant = MayaSurfaceHighLight,
    onSurfaceVariant = MayaOnSurfaceVariantLight,
    surfaceTint = MayaPrimaryLight,
    surfaceBright = Color(0xFFFFFFFF),
    surfaceDim = Color(0xFFDCE7F7),
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFF6FAFF),
    surfaceContainer = Color(0xFFEDF4FF),
    surfaceContainerHigh = Color(0xFFE6EFFC),
    surfaceContainerHighest = Color(0xFFDFEAF9),
    inverseSurface = Color(0xFF0A1A33),
    inverseOnSurface = Color(0xFFEAF4FF),
    error = MayaErrorLight,
    onError = MayaSurfaceLight,
    errorContainer = Color(0xFFFEE2E2),
    onErrorContainer = Color(0xFF7F1D1D),
    outline = MayaOutlineLight,
    outlineVariant = Color(0xFFDCE7F7),
    scrim = Color(0xFF02060D),
)

/**
 * Brand theme: neon blue-glass palette from the MAYA AI mobile mockup.
 * Dynamic color is intentionally off (plan §9.2).
 */
@Composable
fun MayaTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) MayaDarkColors else MayaLightColors,
        typography = MayaTypography,
        shapes = MayaShapes,
        content = content,
    )
}
