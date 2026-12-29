package com.revik.wdt.session.handshake

internal inline fun <R> ByteArray.wipedAfter(consume: (ByteArray) -> R): R =
    try {
        consume(this)
    } finally {
        fill(0)
    }
