package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

open class CaseVectorLoader<C>(
    private val caseFactory: (JsonObject) -> C,
) : VectorLoader {
    override fun fromDocument(document: JsonObject): VectorFile<C> =
        VectorFile(
            header = VectorFileHeader.from(document),
            cases = document.requireObjects("cases").map(caseFactory),
        )

    override fun load(relativePath: String): VectorFile<C> =
        fromDocument(VectorResources.readVectorDocument(relativePath))
}
