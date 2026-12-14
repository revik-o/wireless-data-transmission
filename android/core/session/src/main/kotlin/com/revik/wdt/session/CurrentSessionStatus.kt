package com.revik.wdt.session

import dev.zacsweers.metro.AppScope
import dev.zacsweers.metro.Inject
import dev.zacsweers.metro.SingleIn
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

@Inject
@SingleIn(AppScope::class)
class CurrentSessionStatus {
    private val mutableStatus = MutableStateFlow<SessionStatus>(SessionStatus.Idle)

    val status: StateFlow<SessionStatus> = mutableStatus.asStateFlow()

    fun report(sessionStatus: SessionStatus) {
        mutableStatus.value = sessionStatus
    }
}
