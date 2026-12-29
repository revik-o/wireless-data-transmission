package com.revik.wdt.protocol.identity

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull

class DeviceFingerprintTest {
    @Test
    fun `the short display form shows the first eight bytes as uppercase pairs`() {
        val fingerprint = assertNotNull(DeviceFingerprint.parse("4fa2910c7e13b855".padEnd(64, '0')))

        assertEquals("4F:A2:91:0C:7E:13:B8:55", fingerprint.shortDisplayForm)
    }
}
