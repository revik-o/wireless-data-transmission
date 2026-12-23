package com.revik.wdt.protocol.record

enum class RecordDisposition {
    ACCEPTED,
    CHUNK_VERIFIED,
    CHUNK_DIGEST_MISMATCH,
    WAITS_FOR_ENTRY,
}
