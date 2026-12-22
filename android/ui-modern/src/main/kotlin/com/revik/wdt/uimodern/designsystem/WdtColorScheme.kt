package com.revik.wdt.uimodern.designsystem

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.darkColorScheme

object WdtColorScheme {
    val dark: ColorScheme =
        darkColorScheme(
            primary = WdtDesignTokens.Colors.accentPrimary,
            onPrimary = WdtDesignTokens.Colors.accentOnPrimary,
            primaryContainer = WdtDesignTokens.Colors.accentSoft,
            onPrimaryContainer = WdtDesignTokens.Colors.accentText,
            secondary = WdtDesignTokens.Colors.accentPrimary,
            onSecondary = WdtDesignTokens.Colors.accentOnPrimary,
            secondaryContainer = WdtDesignTokens.Colors.accentSoft,
            onSecondaryContainer = WdtDesignTokens.Colors.accentText,
            tertiary = WdtDesignTokens.Colors.statusInformation,
            onTertiary = WdtDesignTokens.Colors.accentOnPrimary,
            tertiaryContainer = WdtDesignTokens.Colors.statusInformationSoft,
            onTertiaryContainer = WdtDesignTokens.Colors.statusInformation,
            background = WdtDesignTokens.Colors.backgroundCanvas,
            onBackground = WdtDesignTokens.Colors.textPrimary,
            surface = WdtDesignTokens.Colors.backgroundSurface,
            onSurface = WdtDesignTokens.Colors.textPrimary,
            surfaceVariant = WdtDesignTokens.Colors.backgroundRaised,
            onSurfaceVariant = WdtDesignTokens.Colors.textSecondary,
            surfaceContainerLowest = WdtDesignTokens.Colors.backgroundSunken,
            surfaceContainerLow = WdtDesignTokens.Colors.backgroundSurface,
            surfaceContainer = WdtDesignTokens.Colors.backgroundRaised,
            surfaceContainerHigh = WdtDesignTokens.Colors.backgroundHover,
            surfaceContainerHighest = WdtDesignTokens.Colors.backgroundPressed,
            outline = WdtDesignTokens.Colors.borderDefault,
            outlineVariant = WdtDesignTokens.Colors.borderSubtle,
            error = WdtDesignTokens.Colors.statusDanger,
            onError = WdtDesignTokens.Colors.accentOnPrimary,
            errorContainer = WdtDesignTokens.Colors.statusDangerSoft,
            onErrorContainer = WdtDesignTokens.Colors.statusDanger,
            inversePrimary = WdtDesignTokens.Colors.accentOnPrimary,
            inverseSurface = WdtDesignTokens.Colors.textPrimary,
            inverseOnSurface = WdtDesignTokens.Colors.backgroundCanvas,
            surfaceDim = WdtDesignTokens.Colors.backgroundSunken,
            surfaceBright = WdtDesignTokens.Colors.backgroundHover,
            scrim = WdtDesignTokens.Colors.backgroundScrim,
        )
}
