package com.revik.wdt.protocol.network

object ListenerAddressSelector {
    fun select(
        visibility: DeviceVisibility,
        isPairingScreenOpen: Boolean,
        interfaceAddresses: List<InterfaceAddress>,
    ): List<Ipv4Address> {
        if (visibility == DeviceVisibility.HIDDEN && !isPairingScreenOpen) {
            return emptyList()
        }
        val policy = LocalAddressPolicy(interfaceAddresses)
        return interfaceAddresses
            .filter { interfaceAddress -> interfaceAddress.isUp }
            .map { interfaceAddress -> interfaceAddress.subnet.address }
            .filter { address -> policy.allows(address) }
            .distinct()
    }
}
