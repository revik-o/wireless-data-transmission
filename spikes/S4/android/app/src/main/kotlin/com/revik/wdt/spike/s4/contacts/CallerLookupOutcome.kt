package com.revik.wdt.spike.s4.contacts

sealed class CallerLookupOutcome {
    data class Found(
        val displayName: String,
        val photoThumbnailUri: String?,
        val photoByteCount: Int,
    ) : CallerLookupOutcome()

    object NotFound : CallerLookupOutcome()

    data class Failed(val exceptionClassName: String, val exceptionMessage: String?) : CallerLookupOutcome()
}
