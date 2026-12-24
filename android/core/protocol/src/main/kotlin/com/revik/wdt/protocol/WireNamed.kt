package com.revik.wdt.protocol

interface WireNamed {
    val wireName: String
}

internal fun <E : WireNamed> Iterable<E>.named(wireName: String): E? =
    firstOrNull { candidate -> candidate.wireName == wireName }
