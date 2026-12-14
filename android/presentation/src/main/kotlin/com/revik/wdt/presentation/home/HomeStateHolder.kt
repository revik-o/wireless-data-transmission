package com.revik.wdt.presentation.home

import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.CurrentSessionStatus
import com.revik.wdt.session.SessionStatus
import dev.zacsweers.metro.Inject
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

@Inject
class HomeStateHolder(
    private val currentSessionStatus: CurrentSessionStatus,
) {
    val initialViewState: HomeViewState
        get() = viewStateFor(currentSessionStatus.status.value)

    val viewState: Flow<HomeViewState> =
        currentSessionStatus.status.map { sessionStatus -> viewStateFor(sessionStatus) }

    private fun viewStateFor(sessionStatus: SessionStatus): HomeViewState =
        HomeViewState(
            title = UserText.HomePlaceholder,
            sessionStatus = UserText.SessionStatusLabel(sessionStatus),
        )
}
