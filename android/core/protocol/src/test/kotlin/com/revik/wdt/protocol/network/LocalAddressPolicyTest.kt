package com.revik.wdt.protocol.network

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull

class LocalAddressPolicyTest {
    private val interfaceAddress = assertNotNull(Ipv4Address.parse("192.168.1.5"))
    private val broadcastAddress = assertNotNull(Ipv4Address.parse("192.168.1.255"))

    @Test
    fun `only the subnet of an interface that is up refuses its broadcast address`() {
        val subnet = LocalSubnet(interfaceAddress, prefixLength = 24)

        val allowedByState =
            listOf(true, false).map { isUp ->
                LocalAddressPolicy(listOf(InterfaceAddress(subnet, isUp))).allows(broadcastAddress)
            }

        assertEquals(listOf(false, true), allowedByState)
    }
}
