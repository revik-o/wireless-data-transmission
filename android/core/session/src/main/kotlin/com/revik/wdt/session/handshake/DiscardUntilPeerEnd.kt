package com.revik.wdt.session.handshake

import com.revik.wdt.session.ByteConnection

private const val DISCARD_BUFFER_BYTES = 512

internal fun ByteConnection.discardUntilPeerEnd(isStillAwaited: () -> Boolean) {
    val discarded = ByteArray(DISCARD_BUFFER_BYTES)
    do {
        val received = read(discarded, 0, discarded.size)
    } while (received >= 0 && isStillAwaited())
}
