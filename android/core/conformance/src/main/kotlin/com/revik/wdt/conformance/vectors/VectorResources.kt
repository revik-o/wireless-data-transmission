package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.VectorFormatException
import java.io.InputStream

object VectorResources : VectorSource {
    private const val RESOURCE_ROOT = "/com/revik/wdt/conformance"
    private const val VECTOR_FOLDER = "$RESOURCE_ROOT/vectors"
    private const val INDEX_RESOURCE = "$RESOURCE_ROOT/vector-index.tsv"
    private const val PROTOCOL_SPECIFICATION_RESOURCE = "$RESOURCE_ROOT/PROTOCOL.md"

    override fun readVectorDocument(relativePath: String): JsonObject {
        val resourceName = "$VECTOR_FOLDER/$relativePath"
        return VectorDocumentReader.readDocument(open(resourceName), resourceName)
    }

    override fun readIndexText(): String = VectorDocumentReader.readText(open(INDEX_RESOURCE), INDEX_RESOURCE)

    override fun readProtocolSpecificationText(): String =
        VectorDocumentReader.readText(open(PROTOCOL_SPECIFICATION_RESOURCE), PROTOCOL_SPECIFICATION_RESOURCE)

    private fun open(resourceName: String): InputStream =
        VectorResources::class.java.getResourceAsStream(resourceName)
            ?: throw VectorFormatException("resource $resourceName is missing")
}
