package com.revik.wdt.presentation.home

import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.CurrentSessionStatus
import com.revik.wdt.session.SessionStatus
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

@OptIn(ExperimentalCoroutinesApi::class)
class HomeStateHolderTest {
    private val currentSessionStatus = CurrentSessionStatus()
    private val homeStateHolder = HomeStateHolder(currentSessionStatus)

    @Test
    fun `initial view state shows the placeholder title and the idle session status`() {
        val viewState = homeStateHolder.initialViewState

        assertEquals(UserText.HomePlaceholder, viewState.title)
        assertEquals(UserText.SessionStatusLabel(SessionStatus.Idle), viewState.sessionStatus)
    }

    @Test
    fun `view state follows the reported session status`() =
        runTest {
            val emittedViewStates = mutableListOf<HomeViewState>()
            backgroundScope.launch(start = CoroutineStart.UNDISPATCHED) {
                homeStateHolder.viewState.toList(emittedViewStates)
            }
            val connecting = SessionStatus.Connecting(peerName = "Laptop")

            currentSessionStatus.report(connecting)
            runCurrent()

            assertEquals(
                listOf(UserText.SessionStatusLabel(SessionStatus.Idle), UserText.SessionStatusLabel(connecting)),
                emittedViewStates.map { viewState -> viewState.sessionStatus },
            )
        }
}
