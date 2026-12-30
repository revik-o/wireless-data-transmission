package com.revik.wdt.session.handshake

import kotlin.test.AfterTest
import kotlin.test.assertEquals

open class PipeGuardedTest {
    @AfterTest
    fun `no guard of a pipe has fired`() = assertEquals(0, firedPipeGuards.getAndSet(0), "a pipe did not move")
}
