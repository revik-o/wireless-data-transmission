package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

interface VectorLoader {
    fun fromDocument(document: JsonObject): VectorDocument

    fun load(relativePath: String): VectorDocument = fromDocument(VectorResources.readVectorDocument(relativePath))
}
