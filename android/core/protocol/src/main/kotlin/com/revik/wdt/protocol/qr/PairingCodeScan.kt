package com.revik.wdt.protocol.qr

sealed interface PairingCodeScan {
    class Valid(
        val pairingCode: PairingCode,
    ) : PairingCodeScan

    data object InvalidCode : PairingCodeScan

    data object NewerVersion : PairingCodeScan

    data object AddressNotLocal : PairingCodeScan
}
