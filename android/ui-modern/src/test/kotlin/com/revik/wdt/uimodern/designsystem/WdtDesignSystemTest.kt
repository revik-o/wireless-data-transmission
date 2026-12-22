package com.revik.wdt.uimodern.designsystem

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.test.Test
import kotlin.test.assertEquals

class WdtDesignSystemTest {
    @Test
    fun `generated colors keep the alpha byte first`() {
        assertEquals(Color(red = 13, green = 13, blue = 15), WdtDesignTokens.Colors.backgroundCanvas)
        assertEquals(Color(red = 0, green = 0, blue = 0, alpha = 168), WdtDesignTokens.Colors.backgroundScrim)
    }

    @Test
    fun `generated dimensions and text styles hold the token values`() {
        assertEquals(8.dp, WdtDesignTokens.Dimensions.space8)
        assertEquals(16.dp, WdtDesignTokens.Dimensions.screenPaddingPhone)
        assertEquals(20.sp, WdtDesignTokens.TextStyles.titleLarge.fontSize)
        assertEquals(28.sp, WdtDesignTokens.TextStyles.titleLarge.lineHeight)
        assertEquals((-0.2).sp, WdtDesignTokens.TextStyles.titleLarge.letterSpacing)
        assertEquals(WdtDesignTokens.FontFamilies.monospace, WdtDesignTokens.TextStyles.monoSmall.fontFamily)
    }

    @Test
    fun `the color scheme takes the dark theme tokens`() {
        assertEquals(WdtDesignTokens.Colors.backgroundCanvas, WdtColorScheme.dark.background)
        assertEquals(WdtDesignTokens.Colors.backgroundSurface, WdtColorScheme.dark.surface)
        assertEquals(WdtDesignTokens.Colors.textPrimary, WdtColorScheme.dark.onSurface)
        assertEquals(WdtDesignTokens.Colors.statusDanger, WdtColorScheme.dark.error)
        assertEquals(WdtDesignTokens.Colors.textPrimary, WdtColorScheme.dark.inverseSurface)
        assertEquals(WdtDesignTokens.Colors.backgroundSunken, WdtColorScheme.dark.surfaceDim)
    }

    @Test
    fun `the typography gives each Material text role its token text style`() {
        assertEquals(WdtDesignTokens.TextStyles.titleLarge, WdtTypography.standard.titleLarge)
        assertEquals(WdtDesignTokens.TextStyles.bodyMedium, WdtTypography.standard.bodyMedium)
        assertEquals(WdtDesignTokens.TextStyles.labelSmall, WdtTypography.standard.labelSmall)
        assertEquals(WdtDesignTokens.TextStyles.display, WdtTypography.standard.displayMedium)
        assertEquals(WdtDesignTokens.TextStyles.titleLarge, WdtTypography.standard.headlineSmall)
    }
}
