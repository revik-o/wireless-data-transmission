package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class PathVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val profile: String? = fields.optionalString("profile")
    val expected: String? = fields.optionalString("expected")

    companion object : CaseVectorLoader<PathVectorCase>({ fields -> PathVectorCase(fields) })
}
