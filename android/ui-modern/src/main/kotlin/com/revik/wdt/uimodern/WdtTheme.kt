package com.revik.wdt.uimodern

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.revik.wdt.uimodern.designsystem.WdtColorScheme
import com.revik.wdt.uimodern.designsystem.WdtTypography

@Composable
fun WdtTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = WdtColorScheme.dark, typography = WdtTypography.standard) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
            content = content,
        )
    }
}
