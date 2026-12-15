package com.revik.wdt.spike.s3.peer

import com.revik.wdt.spike.s3.connection.StreamSocket
import com.revik.wdt.spike.s3.measure.PrimitiveBenchmark
import com.revik.wdt.spike.s3.measure.RunReport
import com.revik.wdt.spike.s3.session.SenderSettings
import com.revik.wdt.spike.s3.session.TransferReceiver
import com.revik.wdt.spike.s3.session.TransferSender
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.SpikeContract
import kotlinx.coroutines.runBlocking
import java.io.File
import java.net.ServerSocket
import kotlin.system.exitProcess

private const val FAILURE_EXIT_CODE = 1
private const val USAGE_EXIT_CODE = 2

fun main(arguments: Array<String>) {
    if (arguments.isEmpty()) {
        usageFailure()
    }
    val options = parseOptions(arguments.drop(1))
    try {
        when (arguments[0]) {
            "receive" -> printReport(receive(options))
            "send" -> printReport(send(options))
            "benchmark" -> println(PrimitiveBenchmark().run().toJsonLine())
            else -> usageFailure()
        }
    } catch (failure: Exception) {
        System.err.println("s3-kotlin-peer failed: $failure")
        exitProcess(FAILURE_EXIT_CODE)
    }
    exitProcess(0)
}

private fun receive(options: Map<String, String>): RunReport {
    val address = StreamSocket.parseAddress(required(options, "--listen"))
    val outputFile = File(required(options, "--output"))
    ServerSocket().use { serverSocket ->
        serverSocket.reuseAddress = true
        serverSocket.bind(address)
        System.err.println("listening ${serverSocket.inetAddress.hostAddress}:${serverSocket.localPort}")
        return runBlocking { TransferReceiver(serverSocket, outputFile).run() }
    }
}

private fun send(options: Map<String, String>): RunReport {
    val settings =
        SenderSettings.builder()
            .address(StreamSocket.parseAddress(required(options, "--connect")))
            .totalBytes(required(options, "--total-mebibytes").toLong() * SpikeContract.BYTES_PER_MEBIBYTE)
            .chunkBytes((required(options, "--chunk-mebibytes").toLong() * SpikeContract.BYTES_PER_MEBIBYTE).toInt())
            .streamCount(required(options, "--streams").toInt())
            .batchChunks(required(options, "--batch").toLong())
            .flushMode(FlushMode.fromCommandLineName(required(options, "--flush")))
            .build()
    return runBlocking { TransferSender(settings).run() }
}

private fun printReport(report: RunReport) {
    println(report.toJsonLine())
    println("ok")
}

private fun parseOptions(arguments: List<String>): Map<String, String> {
    if (arguments.size % 2 != 0) {
        usageFailure()
    }
    return arguments.chunked(2).associate { pair -> pair[0] to pair[1] }
}

private fun required(options: Map<String, String>, name: String): String = options[name] ?: usageFailure()

private fun usageFailure(): Nothing {
    System.err.println(
        "usage: s3-kotlin-peer receive --listen <address:port> --output <file> | " +
            "send --connect <address:port> --total-mebibytes <n> --chunk-mebibytes <n> --streams <n> --batch <chunks> --flush <none|chunk|batch> | " +
            "benchmark",
    )
    exitProcess(USAGE_EXIT_CODE)
}
