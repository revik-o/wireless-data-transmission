package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.device.Capability
import com.revik.wdt.protocol.network.DeviceVisibility
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals

class ControlMessageEqualityTest {
    @Test
    fun `takes capabilities in another order as the same message with one wire form`() {
        val first = CapabilitiesUpdate(linkedSetOf(Capability.MESSAGE_EVENTS, Capability.TRANSFER))
        val second = CapabilitiesUpdate(linkedSetOf(Capability.TRANSFER, Capability.MESSAGE_EVENTS))

        assertSameMessage(first, second)
        assertEquals(
            """{"type":"capabilitiesUpdate","capabilities":["transfer","messageEvents"]}""",
            ControlMessageEncoder.encode(first).decodeToString(),
        )
        assertNotEquals(first, CapabilitiesUpdate(setOf(Capability.TRANSFER)))
    }

    @Test
    fun `takes allowed call commands in another order as the same message with one wire form`() {
        val first = state(linkedSetOf(CallCommandName.REPLY_WITH_MESSAGE, CallCommandName.ANSWER))
        val second = state(linkedSetOf(CallCommandName.ANSWER, CallCommandName.REPLY_WITH_MESSAGE))

        assertSameMessage(first, second)
        assertEquals(
            """{"type":"phoneAlertState","callEventsShared":true,"messageEventsShared":false,""" +
                """"callCommandsAllowed":["answer","replyWithMessage"]}""",
            ControlMessageEncoder.encode(first).decodeToString(),
        )
        assertNotEquals(first, state(setOf(CallCommandName.ANSWER)))
    }

    @Test
    fun `tells apart messages whose bodies have the same length`() {
        assertNotEquals(presence(batteryPercent = 42), presence(batteryPercent = 43))
    }

    private fun presence(batteryPercent: Int) =
        PresenceStatus
            .builder()
            .visibility(DeviceVisibility.EVERYONE)
            .batteryPercent(batteryPercent)
            .build()

    private fun assertSameMessage(
        first: ControlMessage,
        second: ControlMessage,
    ) {
        assertEquals(first, second)
        assertEquals(first.hashCode(), second.hashCode())
    }

    private fun state(commands: Set<CallCommandName>) =
        PhoneAlertState
            .builder()
            .areCallEventsShared(true)
            .areMessageEventsShared(false)
            .callCommandsAllowed(commands)
            .build()
}
