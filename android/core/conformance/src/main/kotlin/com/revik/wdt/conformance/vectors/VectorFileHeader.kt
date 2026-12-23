package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class VectorFileHeader(
    val vectorSet: String,
    val protocolRevision: String,
) {
    companion object {
        fun from(document: JsonObject): VectorFileHeader =
            VectorFileHeader(
                vectorSet = document.requireString("vectorSet"),
                protocolRevision = document.requireString("protocolRevision"),
            )
    }
}
