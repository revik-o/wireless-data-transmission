package com.revik.wdt.localization

import android.content.Context
import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.SessionStatus
import dev.zacsweers.metro.Inject

@Inject
class UserTextResolver(
    private val context: Context,
) {
    fun resolve(userText: UserText): String =
        when (userText) {
            UserText.HomePlaceholder -> context.getString(R.string.placeholder_home)
            is UserText.SessionStatusLabel -> resolveSessionStatus(userText.sessionStatus)
        }

    private fun resolveSessionStatus(sessionStatus: SessionStatus): String =
        when (sessionStatus) {
            SessionStatus.Idle -> {
                context.getString(R.string.session_status_idle)
            }

            is SessionStatus.Connecting -> {
                context.getString(R.string.session_status_connecting, sessionStatus.peerName)
            }

            is SessionStatus.Established -> {
                context.getString(
                    R.string.session_status_established,
                    sessionStatus.peerName,
                    sessionStatus.protocolVersion.number,
                )
            }
        }
}
