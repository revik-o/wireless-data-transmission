package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class TransferCancelReason(
    override val wireName: String,
) : WireNamed {
    USER_REQUESTED("userRequested"),
    SUPERSEDED("superseded"),
    LIMIT_EXCEEDED("limitExceeded"),
    CLIPBOARD_ITEM_UNAVAILABLE("clipboardItemUnavailable"),
    CLIPBOARD_SYNCHRONIZATION_DISABLED("clipboardSyncDisabled"),
}
