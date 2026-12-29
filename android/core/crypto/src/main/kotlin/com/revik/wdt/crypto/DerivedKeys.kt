package com.revik.wdt.crypto

internal class DerivedKeys(
    val first: ByteArray,
    val second: ByteArray,
) {
    fun wipe() {
        first.fill(0)
        second.fill(0)
    }

    fun transportKeysFor(role: NoiseRole): TransportKeys {
        val isInitiator = role == NoiseRole.INITIATOR
        return TransportKeys(
            sendKey = if (isInitiator) first else second,
            receiveKey = if (isInitiator) second else first,
        )
    }

    fun <R> wipedOnFailure(operation: (DerivedKeys) -> R): R {
        var hasSucceeded = false
        try {
            val outcome = operation(this)
            hasSucceeded = true
            return outcome
        } finally {
            if (!hasSucceeded) wipe()
        }
    }
}
