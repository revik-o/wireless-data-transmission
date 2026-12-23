package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

interface VectorSource {
    fun readIndexText(): String

    fun readProtocolSpecificationText(): String

    fun readVectorDocument(relativePath: String): JsonObject
}
