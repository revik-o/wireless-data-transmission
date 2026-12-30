package com.revik.wdt.session.handshake

import com.revik.wdt.session.ByteConnection

private const val DISCARD_BUFFER_BYTES = 512

internal fun ByteConnection.discardUntilPeerEnd(
    maximumBytes: Long = Long.MAX_VALUE,
    isStillAwaited: () -> Boolean,
) {
    val discarded = ByteArray(DISCARD_BUFFER_BYTES)
    var remainingBytes = maximumBytes
    do {
        val received = read(discarded, 0, minOf(discarded.size.toLong(), remainingBytes).toInt())
        remainingBytes -= received
    } while (received >= 0 && remainingBytes > 0 && isStillAwaited())
}
