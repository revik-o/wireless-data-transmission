package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonReader
import com.revik.wdt.conformance.json.VectorFormatException
import java.io.BufferedReader
import java.io.InputStream
import java.io.InputStreamReader
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction

object VectorDocumentReader {
    fun readDocument(
        stream: InputStream,
        documentName: String,
    ): JsonObject =
        readStrictly(stream, documentName) { reader ->
            JsonReader.read(reader) as? JsonObject ?: throw VectorFormatException("$documentName is not an object")
        }

    fun readText(
        stream: InputStream,
        documentName: String,
    ): String = readStrictly(stream, documentName) { reader -> reader.readText() }

    private fun <T> readStrictly(
        stream: InputStream,
        documentName: String,
        read: (BufferedReader) -> T,
    ): T =
        try {
            strictReader(stream).use(read)
        } catch (codingException: CharacterCodingException) {
            throw VectorFormatException("$documentName is not valid UTF-8: $codingException")
        }

    private fun strictReader(stream: InputStream): BufferedReader {
        val decoder =
            Charsets.UTF_8
                .newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
        return BufferedReader(InputStreamReader(stream, decoder))
    }
}
