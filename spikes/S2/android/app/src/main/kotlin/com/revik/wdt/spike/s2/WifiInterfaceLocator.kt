package com.revik.wdt.spike.s2

import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface

data class LocatedInterface(
    val networkInterface: NetworkInterface,
    val address: Inet4Address,
    val broadcastAddress: InetAddress?,
)

object WifiInterfaceLocator {
    private const val PREFERRED_NAME_PREFIX = "wlan"

    fun locate(): LocatedInterface? {
        val candidates = NetworkInterface.getNetworkInterfaces().toList()
            .filter { networkInterface -> networkInterface.isUp && !networkInterface.isLoopback && networkInterface.supportsMulticast() }
            .mapNotNull { networkInterface -> describe(networkInterface) }
        return candidates.firstOrNull { located -> located.networkInterface.name.startsWith(PREFERRED_NAME_PREFIX) }
            ?: candidates.firstOrNull()
    }

    private fun describe(networkInterface: NetworkInterface): LocatedInterface? {
        val interfaceAddress = networkInterface.interfaceAddresses
            .firstOrNull { candidate -> candidate.address is Inet4Address }
            ?: return null
        return LocatedInterface(networkInterface, interfaceAddress.address as Inet4Address, interfaceAddress.broadcast)
    }
}
