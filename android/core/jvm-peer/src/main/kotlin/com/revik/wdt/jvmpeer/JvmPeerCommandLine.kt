package com.revik.wdt.jvmpeer

import java.io.PrintStream

class JvmPeerCommandLine(
    private val standardOutput: PrintStream,
    private val standardError: PrintStream,
) {
    fun run(arguments: List<String>): JvmPeerExitStatus {
        if (arguments == listOf("--version")) {
            standardOutput.println("wdt-jvm-peer ${JvmPeerVersion.current}")
            return JvmPeerExitStatus.Success
        }
        standardError.println("unsupported arguments: ${arguments.joinToString(separator = " ")}")
        return JvmPeerExitStatus.UsageError
    }
}
