package com.revik.wdt.uimodern.designsystem

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.revik.wdt.designresources.R

object WdtDesignTokens {
    object Colors {
        val backgroundCanvas = Color(0xFF0D0D0F)
        val backgroundSurface = Color(0xFF141417)
        val backgroundRaised = Color(0xFF1C1C21)
        val backgroundSunken = Color(0xFF08080A)
        val backgroundHover = Color(0xFF26262C)
        val backgroundPressed = Color(0xFF33333A)
        val backgroundScrim = Color(0xA8000000)
        val borderSubtle = Color(0xFF26262C)
        val borderDefault = Color(0xFF33333A)
        val borderStrong = Color(0xFF4A4A53)
        val textPrimary = Color(0xFFF5F5F7)
        val textSecondary = Color(0xFF8E8E9A)
        val textTertiary = Color(0xFF6B6B76)
        val textDisabled = Color(0xFF4A4A53)
        val accentPrimary = Color(0xFFD9D9E0)
        val accentOnPrimary = Color(0xFF0D0D0F)
        val accentText = Color(0xFFFFFFFF)
        val accentSoft = Color(0xFF33333A)
        val accentBorder = Color(0xFF6B6B76)
        val statusInformation = Color(0xFF7DB4FF)
        val statusInformationSoft = Color(0xFF12213A)
        val statusWarning = Color(0xFFFFC75A)
        val statusWarningSoft = Color(0xFF33270B)
        val statusDanger = Color(0xFFFF7B7B)
        val statusDangerSoft = Color(0xFF3A1515)
        val dataFolder = Color(0xFFEBEBEF)
        val dataFolderSoft = Color(0xFF26262C)
        val dataImage = Color(0xFF7DB4FF)
        val dataImageSoft = Color(0xFF12213A)
        val dataVideo = Color(0xFFB9A0FF)
        val dataVideoSoft = Color(0xFF221A3D)
        val dataAudio = Color(0xFFFFC75A)
        val dataAudioSoft = Color(0xFF33270B)
        val dataDocument = Color(0xFFFF7B7B)
        val dataDocumentSoft = Color(0xFF3A1515)
        val dataOther = Color(0xFF8E8E9A)
        val dataOtherSoft = Color(0xFF26262C)
    }

    object Dimensions {
        val space0 = 0.dp
        val space2 = 2.dp
        val space4 = 4.dp
        val space6 = 6.dp
        val space8 = 8.dp
        val space12 = 12.dp
        val space16 = 16.dp
        val space20 = 20.dp
        val space24 = 24.dp
        val space32 = 32.dp
        val space40 = 40.dp
        val space48 = 48.dp
        val space64 = 64.dp
        val radiusExtraSmall = 4.dp
        val radiusSmall = 8.dp
        val radiusMedium = 12.dp
        val radiusLarge = 16.dp
        val radiusExtraLarge = 20.dp
        val radiusDoubleExtraLarge = 28.dp
        val radiusFull = 999.dp
        val screenPaddingPhone = 16.dp
        val screenPaddingTablet = 24.dp
        val screenPaddingDesktop = 32.dp
    }

    object FontFamilies {
        val sans =
            FontFamily(
                Font(R.font.inter_regular, FontWeight.W400),
                Font(R.font.inter_medium, FontWeight.W500),
                Font(R.font.inter_semibold, FontWeight.W600),
                Font(R.font.inter_bold, FontWeight.W700),
            )
        val monospace =
            FontFamily(
                Font(R.font.jetbrains_mono_regular, FontWeight.W400),
                Font(R.font.jetbrains_mono_medium, FontWeight.W500),
            )
    }

    object TextStyles {
        val display =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W700,
                fontSize = 40.sp,
                lineHeight = 48.sp,
                letterSpacing = (-0.8).sp,
            )
        val headline =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 28.sp,
                lineHeight = 36.sp,
                letterSpacing = (-0.42).sp,
            )
        val overline =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 11.sp,
                lineHeight = 16.sp,
                letterSpacing = 0.66.sp,
            )
        val titleLarge =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 20.sp,
                lineHeight = 28.sp,
                letterSpacing = (-0.2).sp,
            )
        val titleMedium =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 16.sp,
                lineHeight = 22.sp,
                letterSpacing = (-0.08).sp,
            )
        val titleSmall =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 14.sp,
                lineHeight = 20.sp,
                letterSpacing = 0.sp,
            )
        val bodyLarge =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W400,
                fontSize = 16.sp,
                lineHeight = 24.sp,
                letterSpacing = 0.sp,
            )
        val bodyMedium =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W400,
                fontSize = 14.sp,
                lineHeight = 20.sp,
                letterSpacing = 0.sp,
            )
        val bodySmall =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W400,
                fontSize = 12.sp,
                lineHeight = 16.sp,
                letterSpacing = 0.sp,
            )
        val labelLarge =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W600,
                fontSize = 16.sp,
                lineHeight = 20.sp,
                letterSpacing = 0.sp,
            )
        val labelMedium =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W500,
                fontSize = 14.sp,
                lineHeight = 18.sp,
                letterSpacing = 0.sp,
            )
        val labelSmall =
            TextStyle(
                fontFamily = FontFamilies.sans,
                fontWeight = FontWeight.W500,
                fontSize = 12.sp,
                lineHeight = 16.sp,
                letterSpacing = 0.sp,
            )
        val monoLarge =
            TextStyle(
                fontFamily = FontFamilies.monospace,
                fontWeight = FontWeight.W500,
                fontSize = 26.sp,
                lineHeight = 32.sp,
                letterSpacing = 0.sp,
            )
        val monoMedium =
            TextStyle(
                fontFamily = FontFamilies.monospace,
                fontWeight = FontWeight.W400,
                fontSize = 13.sp,
                lineHeight = 20.sp,
                letterSpacing = 0.sp,
            )
        val monoSmall =
            TextStyle(
                fontFamily = FontFamilies.monospace,
                fontWeight = FontWeight.W500,
                fontSize = 11.sp,
                lineHeight = 14.sp,
                letterSpacing = 0.sp,
            )
    }

    object Motion {
        const val DURATION_FAST = 120
        const val DURATION_STANDARD = 200
        val easingDecelerate = CubicBezierEasing(0f, 0f, 0.2f, 1f)
        val pageTransitionOffset = 24.dp
        const val PROGRESS_UPDATES_PER_SECOND = 4
        const val OFFLINE_DEVICE_OPACITY = 0.55f
    }

    object Icons {
        val size = 24.dp
        const val STROKE_WIDTH = 1.75f
    }
}
