package com.revik.wdt.spike.s2.support

import android.content.Context
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s2.Beacon
import com.revik.wdt.spike.s2.BeaconReceiver
import com.revik.wdt.spike.s2.BeaconSender
import com.revik.wdt.spike.s2.DiscoveryConstants
import com.revik.wdt.spike.s2.LocatedInterface
import com.revik.wdt.spike.s2.WifiInterfaceLocator
import com.revik.wdt.spike.s2.WifiNetworkBinder

object DiscoveryFixture {
    const val FIRST_FINGERPRINT = "00112233445566aa"
    const val SECOND_FINGERPRINT = "00112233445566bb"
    const val HOST_FINGERPRINT = "00112233445566cc"
    const val RECEIVE_WAIT_MILLISECONDS = 3000L
    const val SILENCE_WAIT_MILLISECONDS = 1500L

    val context: Context
        get() = InstrumentationRegistry.getInstrumentation().targetContext

    fun argument(name: String, defaultValue: String): String =
        InstrumentationRegistry.getArguments().getString(name) ?: defaultValue

    fun located(): LocatedInterface = checkNotNull(WifiInterfaceLocator.locate()) { "no multicast capable IPv4 interface" }

    fun firstBeacon() = Beacon("first-device", FIRST_FINGERPRINT, 47100)

    fun secondBeacon() = Beacon("second-device", SECOND_FINGERPRINT, 47101)

    fun receiver(
        beacon: Beacon,
        listenPort: Int = DiscoveryConstants.DISCOVERY_PORT,
        shouldJoinGroup: Boolean = true,
        shouldAnswerQueries: Boolean = true,
    ) = BeaconReceiver(beacon, located(), listenPort, shouldJoinGroup, shouldAnswerQueries, WifiNetworkBinder(context))

    fun sender() = BeaconSender(located(), WifiNetworkBinder(context))
}
