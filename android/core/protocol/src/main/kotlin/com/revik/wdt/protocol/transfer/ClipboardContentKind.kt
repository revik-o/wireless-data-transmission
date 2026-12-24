package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class ClipboardContentKind(
    override val wireName: String,
) : WireNamed {
    NONE("none"),
    IMAGE("image"),
    FILES("files"),
}
