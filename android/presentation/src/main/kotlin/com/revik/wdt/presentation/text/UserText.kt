package com.revik.wdt.presentation.text

import com.revik.wdt.session.SessionStatus

sealed interface UserText {
    data object HomePlaceholder : UserText

    data class SessionStatusLabel(
        val sessionStatus: SessionStatus,
    ) : UserText
}
