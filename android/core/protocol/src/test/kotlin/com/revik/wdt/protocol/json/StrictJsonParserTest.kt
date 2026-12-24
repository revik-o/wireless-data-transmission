package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertSame
import kotlin.test.assertTrue

class StrictJsonParserTest {
    @Test
    fun `flags repeated names, forbidden values and unpaired surrogates at any depth`() {
        val bodies =
            listOf(
                """{"a":[{"b":1,"\u0062":2}]}""",
                """{"a":[null]}""",
                """{"a":9007199254740992}""",
                """{"a":99999999999999999999999}""",
                """{"a":-0}""",
                """{"a":1.0}""",
                """{"a":1E3}""",
                """{"a":"\udc00\ud800"}""",
            )

        bodies.forEach { body -> assertFalse(parse(body).followsLexicalRules, body) }
        assertTrue(parse("""{"a":9007199254740991,"b":"\ud83d\ude00"}""").followsLexicalRules)
    }

    @Test
    fun `reads plain integers with their exact value`() {
        val members = parse("""{"a":0,"b":1230,"c":9007199254740991}""").root.members

        val numbers = members.values.map { value -> (value as JsonValue.JsonInteger).number }

        assertEquals(listOf(0L, 1_230L, 9_007_199_254_740_991L), numbers)
    }

    @Test
    fun `refuses text that is not one object of RFC 8259 syntax`() {
        val bodies =
            listOf(
                "",
                "[]",
                "{}{}",
                """{"a":01}""",
                """{"a":1,}""",
                """{"a":"\u００41"}""",
                """{"a":"\x"}""",
                """{"a":"unterminated""",
                """{"a":""" + "[".repeat(60_000),
            )

        bodies.forEach { body -> assertViolation(body) }
    }

    @Test
    fun `accepts eight levels and refuses nine, also inside an unknown member`() {
        val bodies =
            listOf<(Int) -> String>(
                { arrayCount -> """{"a":""" + "[".repeat(arrayCount) + "]".repeat(arrayCount) + "}" },
                { objectCount -> """{"a":""".repeat(objectCount) + "{}" + "}".repeat(objectCount) },
                { arrayCount ->
                    """{"type":"x","future":{"deep":""" + "[".repeat(arrayCount - 1) + "]".repeat(arrayCount - 1) + "}}"
                },
            )

        bodies.forEach { bodyWithNestedLevels ->
            assertTrue(parse(bodyWithNestedLevels(7)).followsLexicalRules)
            assertViolation(bodyWithNestedLevels(8))
        }
    }

    @Test
    fun `refuses raw control characters in strings and in names`() {
        listOf('\u0000', '\t', '\n', '\u001F').forEach { character ->
            assertViolation("""{"a":"$character"}""")
            assertViolation("""{"$character":1}""")
        }
        assertEquals(" ", textOf("""{"a":" "}"""))
    }

    @Test
    fun `decodes every escape to its own character`() {
        val escapes =
            mapOf(
                """\"""" to "\"",
                """\\""" to "\\",
                """\/""" to "/",
                """\b""" to "\u0008",
                """\f""" to "\u000C",
                """\n""" to "\u000A",
                """\r""" to "\u000D",
                """\t""" to "\u0009",
                """\u0041\u00Ff""" to "A\u00FF",
            )

        escapes.forEach { escape -> assertEquals(escape.value, textOf("""{"a":"${escape.key}"}"""), escape.key) }
    }

    @Test
    fun `treats space, tab, line feed and carriage return as whitespace`() {
        listOf(" ", "\t", "\n", "\r").forEach { space ->
            val body = listOf("", "{", "\"a\"", ":", "[", "1", ",", "2", "]", ",", "\"b\"", ":", "{", "}", "}", "")

            assertTrue(parse(body.joinToString(space)).followsLexicalRules)
        }
        assertViolation("{\u000C}")
    }

    @Test
    fun `a message has exactly one type member with a string value`() {
        val bodies =
            listOf(
                """{}""",
                """{"type":1}""",
                """{"type":null}""",
                """{"type":"a","type":"a"}""",
                """{"type":"a","\u0074ype":"b"}""",
                """{"ty\ud800pe":"a"}""",
            )

        bodies.forEach { body ->
            val exception = assertFailsWith<ProtocolException>(body) { parse(body).requireMessageType() }

            assertEquals(ProtocolFailure.PROTOCOL_VIOLATION, exception.failure, body)
        }
    }

    @Test
    fun `tells other repeated names apart from a repeated type`() {
        val document = parse("""{"type":"b","x":1,"x":2,"nested":{"type":1,"type":2}}""")

        assertEquals("b", document.requireMessageType())
        assertEquals(setOf("x"), document.root.repeatedNames)
        assertFalse(document.followsLexicalRules)
    }

    @Test
    fun `a name with an unpaired surrogate never equals a name of the protocol`() {
        listOf("""ty\ud800pe""", """type\udc00""", """\ud800type""").forEach { name ->
            val document = parse("""{"type":"a","$name":"b"}""")

            assertEquals("a", document.requireMessageType(), name)
            assertEquals(emptySet(), document.root.repeatedNames, name)
            assertFalse(document.followsLexicalRules, name)
        }
    }

    @Test
    fun `refuses a body longer than the maximum of the caller and invalid UTF-8`() {
        val body = """{"a":1}""".encodeToByteArray()

        assertViolation { StrictJsonParser.parse(body, maximumByteCount = body.size - 1) }
        assertViolation { StrictJsonParser.parse(byteArrayOf(0x7B, 0x80.toByte(), 0x7D), maximumByteCount = 3) }
        StrictJsonParser.parse(body, maximumByteCount = body.size)
    }

    @Test
    fun `keeps no set of repeated names for an object that repeats none`() {
        val root = parse("""{"a":{"b":1}}""").root

        assertSame(emptySet<String>(), root.repeatedNames)
        assertSame(emptySet<String>(), (root.members["a"] as JsonValue.JsonObject).repeatedNames)
        assertEquals(setOf("a"), parse("""{"a":1,"a":2,"a":3}""").root.repeatedNames)
        assertEquals(setOf("a", "b"), parse("""{"a":1,"a":2,"b":1,"b":2}""").root.repeatedNames)
    }

    @Test
    fun `keeps the members of a parsed object inside the module`() {
        val publicReaders = JsonValue.JsonObject::class.java.methods.filter { method -> method.name == "getMembers" }

        assertEquals(emptyList(), publicReaders)
    }

    private fun parse(body: String): JsonDocument {
        val bytes = body.encodeToByteArray()
        return StrictJsonParser.parse(bytes, maximumByteCount = bytes.size)
    }

    private fun textOf(body: String): String = (parse(body).root.members["a"] as JsonValue.JsonText).text

    private fun assertViolation(body: String) = assertViolation { parse(body) }

    private fun assertViolation(action: () -> Unit) {
        val exception = assertFailsWith<ProtocolException> { action() }

        assertEquals(ProtocolFailure.PROTOCOL_VIOLATION, exception.failure)
    }
}
