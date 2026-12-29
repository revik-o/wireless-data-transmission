package com.revik.wdt.crypto

internal fun <R> wipedOnFailure(
    wipe: () -> Unit,
    operation: () -> R,
): R {
    var hasSucceeded = false
    try {
        val outcome = operation()
        hasSucceeded = true
        return outcome
    } finally {
        if (!hasSucceeded) wipe()
    }
}
