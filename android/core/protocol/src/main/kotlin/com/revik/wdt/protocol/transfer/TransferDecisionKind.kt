package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class TransferDecisionKind(
    override val wireName: String,
) : WireNamed {
    ACCEPTED("accepted"),
    DECLINED("declined"),
    BUSY("busy"),
    INSUFFICIENT_STORAGE("insufficientStorage"),
}
