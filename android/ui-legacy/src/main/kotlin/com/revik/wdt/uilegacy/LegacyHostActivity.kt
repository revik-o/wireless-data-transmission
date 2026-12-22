package com.revik.wdt.uilegacy

import android.os.Bundle
import android.view.ViewGroup
import android.widget.FrameLayout
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.flowWithLifecycle
import androidx.lifecycle.lifecycleScope
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeStateHolder
import com.revik.wdt.presentation.navigation.Destination
import com.revik.wdt.presentation.navigation.NavigationBackStack
import dev.zacsweers.metro.HasMemberInjections
import dev.zacsweers.metro.Inject
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach

@HasMemberInjections
open class LegacyHostActivity : AppCompatActivity() {
    @Inject
    lateinit var navigationBackStack: NavigationBackStack

    @Inject
    lateinit var homeStateHolder: HomeStateHolder

    @Inject
    lateinit var userTextResolver: UserTextResolver

    private var destinationRenderJob: Job? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val container = FrameLayout(this)
        setContentView(container)
        val popOnBackPressed =
            object : OnBackPressedCallback(false) {
                override fun handleOnBackPressed() {
                    navigationBackStack.pop()
                }
            }
        onBackPressedDispatcher.addCallback(this, popOnBackPressed)
        navigationBackStack.destinations
            .flowWithLifecycle(lifecycle)
            .onEach { destinations ->
                popOnBackPressed.isEnabled = destinations.size > 1
                renderDestination(container, destinations.last())
            }.launchIn(lifecycleScope)
    }

    private fun renderDestination(
        container: ViewGroup,
        destination: Destination,
    ) {
        destinationRenderJob?.cancel()
        container.removeAllViews()
        when (destination) {
            Destination.Home -> renderHome(container)
        }
    }

    private fun renderHome(container: ViewGroup) {
        val homeView = layoutInflater.inflate(R.layout.view_home, container, false)
        container.addView(homeView)
        val homeViewRenderer = HomeViewRenderer(homeView, userTextResolver)
        destinationRenderJob =
            homeStateHolder.viewState
                .flowWithLifecycle(lifecycle)
                .onEach { homeViewState -> homeViewRenderer.render(homeViewState) }
                .launchIn(lifecycleScope)
    }
}
