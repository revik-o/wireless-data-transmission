package com.revik.wdt.spike.s4.support

class CallSimulator {
    fun incomingCall() = command("gsm call $CALLER_NUMBER")

    fun acceptOnPhone() = command("gsm accept $CALLER_NUMBER")

    fun cancel() = command("gsm cancel $CALLER_NUMBER")

    fun resetToIdle() {
        EmulatorConsole.connect().use { console -> console.execute("gsm cancel $CALLER_NUMBER") }
        Thread.sleep(IDLE_SETTLE_MILLISECONDS)
    }

    private fun command(text: String): EmulatorConsole.Response {
        val response = EmulatorConsole.connect().use { console -> console.execute(text) }
        ProbeLog.line("console '$text' -> ok=${response.isOk} ${response.lines}")
        return response
    }

    companion object {
        const val CALLER_NUMBER = "+15555550123"
        const val DEFAULT_TIMEOUT_MILLISECONDS = 15000L
        const val NEGATIVE_WINDOW_MILLISECONDS = 4000L
        private const val IDLE_SETTLE_MILLISECONDS = 1500L
    }
}
