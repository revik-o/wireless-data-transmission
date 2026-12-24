package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class ItemKind(
    override val wireName: String,
) : WireNamed {
    FILE("file"),
    FOLDER("folder"),
}
