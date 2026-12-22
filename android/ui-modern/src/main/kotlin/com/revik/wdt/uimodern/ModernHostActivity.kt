package com.revik.wdt.uimodern

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation3.runtime.NavEntry
import androidx.navigation3.ui.NavDisplay
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeStateHolder
import com.revik.wdt.presentation.navigation.Destination
import com.revik.wdt.presentation.navigation.NavigationBackStack
import dev.zacsweers.metro.HasMemberInjections
import dev.zacsweers.metro.Inject

@HasMemberInjections
open class ModernHostActivity : ComponentActivity() {
    @Inject
    lateinit var navigationBackStack: NavigationBackStack

    @Inject
    lateinit var homeStateHolder: HomeStateHolder

    @Inject
    lateinit var userTextResolver: UserTextResolver

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            WdtTheme {
                val destinations by navigationBackStack.destinations.collectAsStateWithLifecycle()
                val homeViewState by homeStateHolder.viewState
                    .collectAsStateWithLifecycle(initialValue = homeStateHolder.initialViewState)
                NavDisplay(
                    backStack = destinations,
                    onBack = { navigationBackStack.pop() },
                    entryProvider = { destination ->
                        when (destination) {
                            Destination.Home -> {
                                NavEntry(destination) { entryDestination ->
                                    HomeScreen(homeViewState, userTextResolver)
                                }
                            }
                        }
                    },
                )
            }
        }
    }
}
