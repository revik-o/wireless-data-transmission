package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.device.DeviceDescription
import com.revik.wdt.protocol.device.DeviceKind
import com.revik.wdt.protocol.device.Platform
import com.revik.wdt.protocol.identity.UniqueIdentifier
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class MessageBuilderTest {
    @Test
    fun `does not build a phone message without the truncation flag`() {
        val builder =
            PhoneMessage
                .builder()
                .messageIdentifier(requireNotNull(UniqueIdentifier.parse(SAMPLE_IDENTIFIER)))
                .senderAddress("1")
                .messageText("cut")
                .receivedAtEpochMilliseconds(1)

        assertRequired("isTextTruncated") { builder.build() }
        assertEquals(true, builder.isTextTruncated(true).build().isTextTruncated)
    }

    @Test
    fun `does not build a phone alert state without the allowed commands`() {
        val builder =
            PhoneAlertState
                .builder()
                .areCallEventsShared(true)
                .areMessageEventsShared(true)

        assertRequired("callCommandsAllowed") { builder.build() }
        assertEquals(emptySet(), builder.callCommandsAllowed(emptySet()).build().callCommandsAllowed)
    }

    @Test
    fun `does not build a device description without the capabilities`() {
        val builder =
            DeviceDescription
                .builder()
                .deviceKind(DeviceKind.PHONE)
                .platform(Platform.ANDROID)
                .operatingSystemVersion("13")
                .applicationVersion("2.0.0")

        assertRequired("capabilities") { builder.build() }
        assertEquals(emptySet(), builder.capabilities(emptySet()).build().capabilities)
    }

    private fun assertRequired(
        fieldName: String,
        build: () -> Unit,
    ) {
        val exception = assertFailsWith<IllegalArgumentException> { build() }

        assertEquals("$fieldName is required", exception.message)
    }
}
