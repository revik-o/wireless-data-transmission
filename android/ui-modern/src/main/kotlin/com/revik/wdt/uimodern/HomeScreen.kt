package com.revik.wdt.uimodern

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeViewState

@Composable
fun HomeScreen(
    homeViewState: HomeViewState,
    userTextResolver: UserTextResolver,
) {
    Column(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(text = userTextResolver.resolve(homeViewState.title), style = MaterialTheme.typography.titleLarge)
        Text(text = userTextResolver.resolve(homeViewState.sessionStatus), style = MaterialTheme.typography.bodyMedium)
    }
}
