package com.revik.wdt.telephony

enum class CallCommandOutcome(
    val wireValue: String,
) {
    Done("done"),
    Unsupported("unsupported"),
    Failed("failed"),
}
