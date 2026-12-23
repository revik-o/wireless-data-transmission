package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonValue

class ReliabilityVector(
    val fields: JsonObject,
) : VectorDocument {
    override val header: VectorFileHeader = VectorFileHeader.from(fields)
    val name: String = fields.requireString("name")
    val role: String = fields.requireString("role")
    val configuration: JsonObject = fields.requireObject("configuration")
    val steps: List<ReliabilityStep> = fields.requireObjects("steps").map { step -> ReliabilityStep(step) }
    val tableRows: List<JsonValue> = fields.requireArray("tableRows")
    override val caseCount: Int get() = steps.size

    companion object : VectorLoader {
        override fun fromDocument(document: JsonObject): ReliabilityVector = ReliabilityVector(document)

        override fun load(relativePath: String): ReliabilityVector =
            fromDocument(VectorResources.readVectorDocument(relativePath))
    }
}
