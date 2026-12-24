package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class ChunkRejectionReason(
    override val wireName: String,
) : WireNamed {
    DIGEST_MISMATCH("digestMismatch"),
    WRITE_FAILED("writeFailed"),
}
