package com.revik.wdt.protocol.discovery

private const val ANNOUNCE_CODE: Byte = 1
private const val QUERY_CODE: Byte = 2
private const val REPLY_CODE: Byte = 3
private const val GOODBYE_CODE: Byte = 4

enum class DatagramKind(
    val code: Byte,
) {
    ANNOUNCE(ANNOUNCE_CODE),
    QUERY(QUERY_CODE),
    REPLY(REPLY_CODE),
    GOODBYE(GOODBYE_CODE),
}
