package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException
import java.io.ByteArrayInputStream
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class VectorDocumentReaderTest {
    @Test
    fun `reads a utf8 document with characters outside ascii`() {
        val stream = ByteArrayInputStream("""{"name": "привіт é"}""".toByteArray(Charsets.UTF_8))

        val document = VectorDocumentReader.readDocument(stream, "sas/codes.json")

        assertEquals("привіт é", document.requireString("name"))
    }

    @Test
    fun `rejects a document with a malformed utf8 byte instead of replacing the byte`() {
        val prefix = """{"name": "a""".toByteArray(Charsets.UTF_8)
        val suffix = """"}""".toByteArray(Charsets.UTF_8)
        val bytes = prefix + MALFORMED_BYTE + suffix

        val exception =
            assertFailsWith<VectorFormatException> {
                VectorDocumentReader.readDocument(ByteArrayInputStream(bytes), "sas/codes.json")
            }

        assertTrue(exception.message.orEmpty().startsWith("sas/codes.json is not valid UTF-8"), exception.message)
    }

    @Test
    fun `rejects malformed utf8 in a text resource`() {
        assertFailsWith<VectorFormatException> {
            VectorDocumentReader.readText(ByteArrayInputStream(MALFORMED_BYTE), "vector-index.tsv")
        }
    }

    @Test
    fun `rejects a document that is not an object`() {
        val stream = ByteArrayInputStream("[]".toByteArray(Charsets.UTF_8))

        assertFailsWith<VectorFormatException> { VectorDocumentReader.readDocument(stream, "sas/codes.json") }
    }

    private companion object {
        val MALFORMED_BYTE = byteArrayOf(0xFF.toByte())
    }
}
