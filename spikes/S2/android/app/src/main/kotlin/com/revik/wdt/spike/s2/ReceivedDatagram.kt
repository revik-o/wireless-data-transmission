package com.revik.wdt.spike.s2

import java.net.InetSocketAddress

data class ReceivedDatagram(
    val message: DiscoveryMessage,
    val source: InetSocketAddress,
)
