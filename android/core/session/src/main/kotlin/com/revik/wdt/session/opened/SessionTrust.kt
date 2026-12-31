package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.EstablishedHandshake
import com.revik.wdt.session.sessionFailureOf
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

private val removal = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)

internal class SessionTrust(
    private val handshake: EstablishedHandshake,
    private val ending: SessionEnding,
) {
    val isRemoved: Boolean get() = comparison().getOrDefault(true)

    fun endsSessionIfRemoved(): Boolean {
        val failure =
            comparison().fold(
                onSuccess = { isNowRemoved -> if (isNowRemoved) removal else null },
                onFailure = { thrown -> sessionFailureOf(thrown) },
            )
        failure?.let(ending::endDroppingReceived)
        return failure != null
    }

    suspend fun watch() {
        val watching =
            runCatching {
                handshake.trustView.subscribeRevocations().collect { notice -> endsSessionIfRemoved() }
            }
        currentCoroutineContext().ensureActive()
        val thrown = watching.exceptionOrNull() ?: IllegalStateException("the revocation stream has ended")
        ending.endDroppingReceived(sessionFailureOf(thrown))
    }

    private fun comparison(): Result<Boolean> =
        runCatching { handshake.admission.isRemovedIn(handshake.trustView, handshake.remoteFingerprint) }
}
