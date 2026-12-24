package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class ResumeReportVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val journalEntries: List<JsonObject> = fields.requireObject("journal").requireObjects("entries")
    val pages: List<JsonObject> = fields.requireObjects("pages")
    val expected: String = fields.requireString("expected")
    val malformedPageIndex: Long? =
        if (expected == "malformedMessage") fields.requireInteger("malformedPageIndex") else null

    companion object : CaseVectorLoader<ResumeReportVectorCase>({ fields -> ResumeReportVectorCase(fields) })
}
