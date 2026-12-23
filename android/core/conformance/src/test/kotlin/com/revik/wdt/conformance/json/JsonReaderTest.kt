package com.revik.wdt.conformance.json

import java.io.StringReader
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertSame

class JsonReaderTest {
    @Test
    fun `reads nested objects arrays and scalars in member order`() {
        val document =
            read("""{"name": "case", "count": -12, "nested": {"flags": [true, false, null]}, "ratio": 1.5e-3}""")
                as JsonObject

        assertEquals(listOf("name", "count", "nested", "ratio"), document.memberNames.toList())
        assertEquals("case", document.requireString("name"))
        assertEquals(-12, document.requireInteger("count"))
        val flags = document.requireObject("nested").requireArray("flags")
        assertEquals(listOf(JsonBoolean.TRUE, JsonBoolean.FALSE, JsonNull), flags)
    }

    @Test
    fun `keeps the exact text of a number`() {
        val number = read("1.5E+10") as JsonNumber

        assertEquals("1.5E+10", number.text)
    }

    @Test
    fun `decodes every escape and a surrogate pair`() {
        val text = read(""""\"\\\/\b\f\n\r\t\u00e9\ud83d\ude00"""") as JsonString
        val expectedCharacters = listOf('"', '\\', '/', '\b', '\u000C', '\n', '\r', '\t', 'é', '\uD83D', '\uDE00')

        assertEquals(expectedCharacters.joinToString(separator = ""), text.text)
    }

    @Test
    fun `keeps an escaped unpaired surrogate`() {
        val text = read(""""\ud800"""") as JsonString

        assertEquals("\uD800", text.text)
    }

    @Test
    fun `reads empty containers`() {
        val document = read(""" { "empty" : [ ] , "object" : { } } """) as JsonObject

        assertEquals(emptyList(), document.requireArray("empty"))
        assertEquals(emptySet(), document.requireObject("object").memberNames)
    }

    @Test
    fun `rejects a repeated member name`() {
        assertRejected("""{"name": 1, "name": 2}""")
    }

    @Test
    fun `rejects a leading zero`() {
        assertRejected("01")
    }

    @Test
    fun `rejects a fraction without digits`() {
        assertRejected("1.")
    }

    @Test
    fun `rejects content after the document`() {
        assertRejected("{} {}")
    }

    @Test
    fun `rejects a raw control character in a string`() {
        assertRejected("\"a\u0001b\"")
    }

    @Test
    fun `rejects an unknown escape`() {
        assertRejected(""""\x"""")
    }

    @Test
    fun `rejects a trailing comma`() {
        assertRejected("[1, 2,]")
    }

    @Test
    fun `rejects a truncated document`() {
        assertRejected("""{"name": "case"""")
    }

    @Test
    fun `rejects a misspelled literal`() {
        assertRejected("nul")
    }

    @Test
    fun `reports a member of the wrong type`() {
        val document = read("""{"name": 1}""") as JsonObject

        assertFailsWith<VectorFormatException> { document.requireString("name") }
    }

    @Test
    fun `reports a missing member and returns null for a missing optional member`() {
        val document = read("{}") as JsonObject

        assertFailsWith<VectorFormatException> { document.requireObject("setup") }
        assertEquals(null, document.optionalString("schema"))
    }

    @Test
    fun `reports a fractional number read as an integer`() {
        val document = read("""{"count": 2.5}""") as JsonObject

        assertFailsWith<VectorFormatException> { document.requireInteger("count") }
    }

    @Test
    fun `reads the same null instance for every null`() {
        val elements = (read("[null, null]") as JsonArray).elements

        assertSame(elements[0], elements[1])
    }

    private fun read(text: String): JsonValue = JsonReader.read(StringReader(text))

    private fun assertRejected(text: String) {
        assertFailsWith<VectorFormatException> { read(text) }
    }
}
