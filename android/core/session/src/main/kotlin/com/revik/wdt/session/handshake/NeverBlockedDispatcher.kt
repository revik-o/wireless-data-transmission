package com.revik.wdt.session.handshake

import kotlinx.coroutines.CoroutineDispatcher

class NeverBlockedDispatcher(
    val dispatcher: CoroutineDispatcher,
)
