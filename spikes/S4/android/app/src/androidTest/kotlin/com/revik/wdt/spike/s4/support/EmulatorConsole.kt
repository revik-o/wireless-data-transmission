package com.revik.wdt.spike.s4.support

import androidx.test.platform.app.InstrumentationRegistry
import java.io.BufferedReader
import java.io.Closeable
import java.io.InputStreamReader
import java.net.InetSocketAddress
import java.net.Socket

class EmulatorConsole private constructor(
    private val socket: Socket,
) : Closeable {
    private val reader = BufferedReader(InputStreamReader(socket.getInputStream(), Charsets.US_ASCII))
    private val writer = socket.getOutputStream()

    data class Response(val isOk: Boolean, val lines: List<String>)

    fun execute(command: String): Response {
        writer.write("$command\r\n".toByteArray(Charsets.US_ASCII))
        writer.flush()
        return readResponse()
    }

    private fun readResponse(): Response {
        val lines = ArrayList<String>()
        while (true) {
            val line = reader.readLine() ?: return Response(false, lines)
            if (line == OK_LINE) {
                return Response(true, lines)
            }
            if (line.startsWith(FAILURE_PREFIX)) {
                lines.add(line)
                return Response(false, lines)
            }
            lines.add(line)
        }
    }

    override fun close() {
        socket.close()
    }

    companion object {
        private const val HOST_ADDRESS = "10.0.2.2"
        private const val CONNECT_TIMEOUT_MILLISECONDS = 5000
        private const val READ_TIMEOUT_MILLISECONDS = 10000
        private const val OK_LINE = "OK"
        private const val FAILURE_PREFIX = "KO"

        fun port(): Int = argument("consolePort").toInt()

        fun connect(): EmulatorConsole {
            val socket = Socket()
            socket.connect(InetSocketAddress(HOST_ADDRESS, port()), CONNECT_TIMEOUT_MILLISECONDS)
            socket.soTimeout = READ_TIMEOUT_MILLISECONDS
            val console = EmulatorConsole(socket)
            console.readResponse()
            val authentication = console.execute("auth ${argument("consoleToken")}")
            check(authentication.isOk) { "console authentication failed: ${authentication.lines}" }
            return console
        }

        private fun argument(name: String): String =
            checkNotNull(InstrumentationRegistry.getArguments().getString(name)) { "missing instrumentation argument $name" }
    }
}
