package com.revik.wdt.jvmpeer

import java.io.ByteArrayOutputStream
import java.io.PrintStream
import kotlin.test.Test
import kotlin.test.assertEquals

class JvmPeerCommandLineTest {
    private val outputBytes = ByteArrayOutputStream()
    private val errorBytes = ByteArrayOutputStream()
    private val commandLine = JvmPeerCommandLine(PrintStream(outputBytes, true), PrintStream(errorBytes, true))

    @Test
    fun `version flag prints the peer name and the project version`() {
        val exitStatus = commandLine.run(listOf("--version"))

        assertEquals(JvmPeerExitStatus.Success, exitStatus)
        assertEquals("wdt-jvm-peer 2.0.0", outputBytes.toString().trim())
    }

    @Test
    fun `unknown arguments exit with the usage error code`() {
        val exitStatus = commandLine.run(listOf("unknown"))

        assertEquals(JvmPeerExitStatus.UsageError, exitStatus)
    }
}
