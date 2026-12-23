package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class NoiseVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val kind: String? = fields.optionalString("kind")
    val expected: String? = fields.optionalString("expected")

    companion object : CaseVectorLoader<NoiseVectorCase>({ fields -> NoiseVectorCase(fields) })
}
