package com.revik.wdt.jvmpeer

enum class JvmPeerExitStatus(
    val code: Int,
) {
    Success(code = 0),
    UsageError(code = 2),
}
