package com.revik.wdt.session.trust

import com.revik.wdt.protocol.error.ErrorCode

internal sealed interface TrustDecision {
    class Admitted(
        val admission: TrustAdmission,
    ) : TrustDecision

    data class Refused(
        val errorCode: ErrorCode,
        val isStranger: Boolean,
    ) : TrustDecision
}
