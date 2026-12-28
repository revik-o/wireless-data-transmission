package com.revik.wdt.crypto

internal enum class HandshakeToken {
    EPHEMERAL,
    STATIC,
    EPHEMERAL_EPHEMERAL,
    EPHEMERAL_STATIC,
    STATIC_EPHEMERAL,
}
