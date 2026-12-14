package com.revik.wdt.spike.s1.crosslanguage

import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s1.contract.ContractInitiator
import com.revik.wdt.spike.s1.device.DeviceLog
import org.junit.Test
import java.net.InetSocketAddress
import kotlin.test.assertEquals
import kotlin.test.assertNotNull

class HostRustResponderTest {
    @Test
    fun kotlinInitiatorOnTheDeviceCompletesTheContractAgainstTheHostRustResponder() {
        val arguments = InstrumentationRegistry.getArguments()
        val peerPort = assertNotNull(arguments.getString(PEER_PORT_ARGUMENT), "missing instrumentation argument $PEER_PORT_ARGUMENT")
        val peerHost = arguments.getString(PEER_HOST_ARGUMENT) ?: EMULATOR_HOST_ADDRESS

        val outcome = ContractInitiator().connectAndRun(InetSocketAddress(peerHost, peerPort.toInt()))

        DeviceLog.line("handshake-hash ${outcome.handshakeHashHexadecimal}")
        assertEquals(HASH_HEXADECIMAL_LENGTH, outcome.handshakeHashHexadecimal.length)
    }

    private companion object {
        const val PEER_PORT_ARGUMENT = "s1PeerPort"
        const val PEER_HOST_ARGUMENT = "s1PeerHost"
        const val EMULATOR_HOST_ADDRESS = "10.0.2.2"
        const val HASH_HEXADECIMAL_LENGTH = 64
    }
}
