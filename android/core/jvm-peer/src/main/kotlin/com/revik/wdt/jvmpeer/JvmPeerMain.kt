package com.revik.wdt.jvmpeer

import kotlin.system.exitProcess

fun main(arguments: Array<String>) {
    val exitStatus = JvmPeerCommandLine(standardOutput = System.out, standardError = System.err).run(arguments.toList())
    exitProcess(exitStatus.code)
}
