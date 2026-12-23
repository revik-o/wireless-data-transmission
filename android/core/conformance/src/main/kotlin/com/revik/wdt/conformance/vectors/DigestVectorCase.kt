package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class DigestVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val entrySizeBytes: Long = fields.requireInteger("entrySizeBytes")

    companion object : CaseVectorLoader<DigestVectorCase>({ fields -> DigestVectorCase(fields) })
}
