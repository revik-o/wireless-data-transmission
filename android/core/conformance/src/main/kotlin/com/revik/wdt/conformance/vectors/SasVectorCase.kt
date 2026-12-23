package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class SasVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")

    companion object : CaseVectorLoader<SasVectorCase>({ fields -> SasVectorCase(fields) })
}
