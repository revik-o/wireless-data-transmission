package com.revik.wdt.spike.s2

sealed interface DiscoveryMessage {
    data class BeaconMessage(val beacon: Beacon) : DiscoveryMessage

    data object QueryMessage : DiscoveryMessage
}
