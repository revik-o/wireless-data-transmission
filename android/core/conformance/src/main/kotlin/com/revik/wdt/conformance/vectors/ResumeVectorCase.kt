package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class ResumeVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val transferIdentifier: String = fields.requireString("transferIdentifier")
    val journal: JsonObject = fields.requireObject("journal")
    val expectedPages: List<JsonObject> = fields.requireObjects("expectedPages")

    companion object : CaseVectorLoader<ResumeVectorCase>({ fields -> ResumeVectorCase(fields) })
}
