package com.revik.wdt.protocol.error

import com.revik.wdt.protocol.error.RecoveryClass.NEEDS_USER
import com.revik.wdt.protocol.error.RecoveryClass.PERMANENT
import com.revik.wdt.protocol.error.RecoveryClass.PER_ENTRY
import com.revik.wdt.protocol.error.RecoveryClass.TRANSIENT

enum class ErrorCode(
    val wireName: String,
    vararg recoveryClasses: RecoveryClass,
) {
    VERSION_UNSUPPORTED("versionUnsupported", PERMANENT),
    UNTRUSTED_PEER("untrustedPeer", PERMANENT),
    DUPLICATE_SESSION("duplicateSession", TRANSIENT),
    PAIRING_REJECTED("pairingRejected", PERMANENT),
    SAS_MISMATCH("sasMismatch", PERMANENT),
    PAIRING_TIMED_OUT("pairingTimedOut", PERMANENT),
    TRANSFER_DECLINED("transferDeclined", PERMANENT),
    TRANSFER_NOT_FOUND("transferNotFound", PERMANENT),
    TRANSFER_EXPIRED("transferExpired", PERMANENT),
    INSUFFICIENT_STORAGE("insufficientStorage", NEEDS_USER),
    STORAGE_UNAVAILABLE("storageUnavailable", NEEDS_USER),
    FILE_TOO_LARGE_FOR_DESTINATION("fileTooLargeForDestination", PER_ENTRY),
    PATH_REJECTED("pathRejected", PER_ENTRY),
    DIGEST_MISMATCH("digestMismatch", PER_ENTRY),
    ENTRY_DIGEST_MISMATCH("entryDigestMismatch", PER_ENTRY),
    PARTIAL_DATA_LOST("partialDataLost", TRANSIENT),
    SOURCE_CHANGED("sourceChanged", PER_ENTRY),
    SOURCE_DELETED("sourceDeleted", PER_ENTRY),
    SOURCE_UNREADABLE("sourceUnreadable", PER_ENTRY),
    LIMIT_EXCEEDED("limitExceeded", TRANSIENT, PERMANENT),
    RATE_LIMITED("rateLimited", PERMANENT),
    BUSY("busy", TRANSIENT, PERMANENT),
    UNSUPPORTED_MESSAGE_TYPE("unsupportedMessageType"),
    UNEXPECTED_MESSAGE("unexpectedMessage"),
    MALFORMED_MESSAGE("malformedMessage", PERMANENT),
    PERMISSION_DENIED("permissionDenied", PER_ENTRY),
    CALL_UNSUPPORTED("callUnsupported"),
    CANCELLED("cancelled", PERMANENT),
    INTERNAL_ERROR("internalError", PERMANENT),
    ;

    val recoveryClasses: Set<RecoveryClass> = recoveryClasses.toSet()

    val isEntryOutcome: Boolean get() = PER_ENTRY in recoveryClasses || this == INTERNAL_ERROR

    companion object {
        fun fromWireName(wireName: String): ErrorCode? = entries.firstOrNull { code -> code.wireName == wireName }
    }
}
