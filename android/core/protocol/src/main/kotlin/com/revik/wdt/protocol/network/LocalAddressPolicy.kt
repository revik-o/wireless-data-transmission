package com.revik.wdt.protocol.network

class LocalAddressPolicy(
    interfaceAddresses: List<InterfaceAddress>,
) {
    private val localSubnets =
        interfaceAddresses
            .filter { interfaceAddress -> interfaceAddress.isUp }
            .map { interfaceAddress -> interfaceAddress.subnet }

    fun allows(address: Ipv4Address): Boolean =
        allowedRanges.any { range -> address.bits shr range.hostBits == range.prefix } &&
            localSubnets.none { subnet -> subnet.isNetworkOrBroadcastAddress(address) }

    private class AllowedRange(
        val prefix: Long,
        val hostBits: Int,
    )

    private companion object {
        val allowedRanges =
            listOf(
                AllowedRange(prefix = 0x0A, hostBits = 24),
                AllowedRange(prefix = 0xAC1, hostBits = 20),
                AllowedRange(prefix = 0xC0A8, hostBits = 16),
                AllowedRange(prefix = 0xA9FE, hostBits = 16),
            )
    }
}
