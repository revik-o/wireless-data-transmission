package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class RestartReason(
    override val wireName: String,
) : WireNamed {
    SOURCE_CHANGED("sourceChanged"),
    ENTRY_DIGEST_MISMATCH("entryDigestMismatch"),
}
