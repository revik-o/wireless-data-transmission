package com.revik.wdt.spike.s3.crosslanguage

import java.io.BufferedReader
import java.io.File
import java.io.InputStreamReader
import java.util.concurrent.TimeUnit

class RustPeerProcess private constructor(private val process: Process) : AutoCloseable {
    private val standardError = BufferedReader(InputStreamReader(process.errorStream, Charsets.UTF_8))
    private val standardOutput = BufferedReader(InputStreamReader(process.inputStream, Charsets.UTF_8))

    fun readListeningPort(): Int {
        val line = standardError.readLine() ?: error("the Rust peer printed nothing on standard error")
        check(line.startsWith("listening ")) { "unexpected first line: $line" }
        return line.substringAfterLast(':').toInt()
    }

    fun awaitSuccessfulReport(): String {
        check(process.waitFor(WAIT_SECONDS, TimeUnit.SECONDS)) { "the Rust peer did not finish" }
        val reportLine = standardOutput.readLine()
        val statusLine = standardOutput.readLine()
        check(process.exitValue() == 0 && statusLine == "ok") {
            "the Rust peer failed with ${process.exitValue()}: ${standardError.readText()}"
        }
        return checkNotNull(reportLine)
    }

    override fun close() {
        if (process.isAlive) {
            process.destroyForcibly()
        }
    }

    companion object {
        private const val WAIT_SECONDS = 120L

        fun binary(): File {
            val path = checkNotNull(System.getProperty("s3.peer.binary")) { "s3.peer.binary is not set" }
            val binary = File(path)
            check(binary.canExecute()) { "build the Rust peer first: cd spikes/S3/desktop && cargo build --release ($path)" }
            return binary
        }

        fun start(vararg arguments: String): RustPeerProcess =
            RustPeerProcess(ProcessBuilder(listOf(binary().absolutePath) + arguments).start())
    }
}
