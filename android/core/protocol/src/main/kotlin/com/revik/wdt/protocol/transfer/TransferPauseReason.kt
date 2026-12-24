package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class TransferPauseReason(
    override val wireName: String,
) : WireNamed {
    USER_REQUESTED("userRequested"),
    INSUFFICIENT_STORAGE("insufficientStorage"),
    STORAGE_UNAVAILABLE("storageUnavailable"),
}
