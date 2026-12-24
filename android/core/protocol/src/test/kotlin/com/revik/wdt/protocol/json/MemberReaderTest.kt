package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

class MemberReaderTest {
    private val members =
        reader(
            """{"items":[{"name":"one"},{"name":"two"}],"mixed":[{},1],"text":"a","number":3,"inner":{"name":"b"}}""",
        )

    @Test
    fun `reads the members of nested objects`() {
        val names = members.objects("items", 1..2).map { item -> item.text("name") }

        assertEquals(listOf("one", "two"), names)
        assertEquals("b", members.nested("inner").text("name"))
        assertNull(members.optionalText("absent"))
        assertNull(members.optionalInteger("absent", 0..1L))
    }

    @Test
    fun `refuses with the failure that was given`() {
        val refused =
            listOf<() -> Unit>(
                { members.objects("items", 1..1) },
                { members.objects("items", 3..4) },
                { members.objects("mixed", 0..2) },
                { members.texts("mixed", 0..2) },
                { members.objects("absent", 0..2) },
                { members.nested("text") },
                { members.nested("absent") },
                { members.text("number") },
                { members.integer("number", 4..5L) },
                { members.boolean("absent") },
                {
                    members
                        .objects("items", 2..2)
                        .first()
                        .text("absent")
                },
            )

        refused.forEach { read ->
            val exception = assertFailsWith<ProtocolException> { read() }
            assertEquals(ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID, exception.failure)
        }
    }

    private fun reader(text: String) =
        MemberReader(
            StrictJsonParser.parse(text.encodeToByteArray(), text.length).root.members,
            ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID,
        )
}
