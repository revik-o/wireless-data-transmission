package com.revik.wdt.session.opened

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlin.coroutines.CoroutineContext

internal class SuspensionCountingDispatcher(
    private val threads: CoroutineDispatcher = Dispatchers.IO,
) : CoroutineDispatcher() {
    private val running = MutableStateFlow(0)

    override fun dispatch(
        context: CoroutineContext,
        block: Runnable,
    ) {
        running.update { count -> count + 1 }
        threads.dispatch(context) {
            try {
                block.run()
            } finally {
                running.update { count -> count - 1 }
            }
        }
    }

    suspend fun awaitRunning(expected: Int) = running.first { count -> count == expected }
}
