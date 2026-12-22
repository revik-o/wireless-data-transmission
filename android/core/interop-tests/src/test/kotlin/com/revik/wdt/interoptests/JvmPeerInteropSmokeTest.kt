package com.revik.wdt.interoptests

import com.revik.wdt.jvmpeer.JvmPeerCommandLine
import java.io.ByteArrayOutputStream
import java.io.PrintStream
import kotlin.test.Test
import kotlin.test.assertTrue

class JvmPeerInteropSmokeTest {
    @Test
    fun `jvm peer is reachable from the interop suite and reports its version`() {
        val outputBytes = ByteArrayOutputStream()
        val commandLine = JvmPeerCommandLine(PrintStream(outputBytes, true), PrintStream(ByteArrayOutputStream(), true))

        commandLine.run(listOf("--version"))

        assertTrue(outputBytes.toString().startsWith("wdt-jvm-peer "))
    }
}
