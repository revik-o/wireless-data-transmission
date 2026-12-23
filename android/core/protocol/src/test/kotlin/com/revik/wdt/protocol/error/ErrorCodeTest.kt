package com.revik.wdt.protocol.error

import com.revik.wdt.protocol.error.RecoveryClass.NEEDS_USER
import com.revik.wdt.protocol.error.RecoveryClass.PERMANENT
import com.revik.wdt.protocol.error.RecoveryClass.PER_ENTRY
import com.revik.wdt.protocol.error.RecoveryClass.TRANSIENT
import kotlin.test.Test
import kotlin.test.assertEquals

class ErrorCodeTest {
    @Test
    fun `every error code has the recovery classes of the specification`() {
        val namesByClasses =
            ErrorCode.entries.groupBy({ code -> code.recoveryClasses }, { code -> code.wireName })

        assertEquals(
            mapOf(
                setOf(PERMANENT) to
                    words(
                        "versionUnsupported untrustedPeer pairingRejected sasMismatch pairingTimedOut " +
                            "transferDeclined transferNotFound transferExpired rateLimited malformedMessage " +
                            "cancelled internalError",
                    ),
                setOf(TRANSIENT) to words("duplicateSession partialDataLost"),
                setOf(NEEDS_USER) to words("insufficientStorage storageUnavailable"),
                setOf(PER_ENTRY) to
                    words(
                        "fileTooLargeForDestination pathRejected digestMismatch entryDigestMismatch " +
                            "sourceChanged sourceDeleted sourceUnreadable permissionDenied",
                    ),
                setOf(TRANSIENT, PERMANENT) to words("limitExceeded busy"),
                emptySet<RecoveryClass>() to words("unsupportedMessageType unexpectedMessage callUnsupported"),
            ),
            namesByClasses,
        )
    }

    @Test
    fun `entry outcomes are the codes that the specification lists`() {
        val entryOutcomes = ErrorCode.entries.filter { code -> code.isEntryOutcome }.map { code -> code.wireName }

        assertEquals(
            words(
                "fileTooLargeForDestination pathRejected digestMismatch entryDigestMismatch " +
                    "sourceChanged sourceDeleted sourceUnreadable permissionDenied internalError",
            ),
            entryOutcomes,
        )
    }

    private fun words(text: String): List<String> = text.split(' ')
}
