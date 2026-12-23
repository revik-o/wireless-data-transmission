package com.revik.wdt.protocol.network

data class LocalSubnet(
    val address: Ipv4Address,
    val prefixLength: Int,
) {
    init {
        require(prefixLength in 0..ADDRESS_BITS) { "prefixLength is outside 0 to 32" }
    }

    fun isNetworkOrBroadcastAddress(candidate: Ipv4Address): Boolean {
        val hostMask = (1L shl (ADDRESS_BITS - prefixLength)) - 1
        val networkAddress = address.bits and hostMask.inv()
        return prefixLength <= LONGEST_PREFIX_WITH_BROADCAST &&
            (candidate.bits == networkAddress || candidate.bits == (networkAddress or hostMask))
    }

    private companion object {
        const val ADDRESS_BITS = 32
        const val LONGEST_PREFIX_WITH_BROADCAST = 30
    }
}
