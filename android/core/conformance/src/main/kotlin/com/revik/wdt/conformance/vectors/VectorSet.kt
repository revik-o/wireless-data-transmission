package com.revik.wdt.conformance.vectors

enum class VectorSet(
    val folderName: String,
    private val folderLoader: VectorLoader,
    private val loadersByFile: Map<String, VectorLoader> = emptyMap(),
) {
    DIGESTS("digests", DigestVectorCase),
    DISCOVERY("discovery", DiscoveryVectorCase),
    MESSAGES("messages", MessageVectorCase),
    NOISE("noise", NoiseVectorCase),
    PATHS("paths", PathVectorCase),
    QR("qr", QrVectorCase),
    RECORDS("records", RecordVectorCase),
    RELIABILITY("reliability", ReliabilityVector),
    RESUME("resume", ResumeVectorCase, mapOf("resume/report-checks.json" to ResumeReportVectorCase)),
    SAS("sas", SasVectorCase),
    SCENARIOS("scenarios", ScenarioVectorCase),
    TEXT("text", TextVectorCase),
    TRACE("trace", TraceVectorCase),
    ;

    fun loaderFor(relativePath: String): VectorLoader = loadersByFile[relativePath] ?: folderLoader

    companion object {
        fun forFolder(folderName: String): VectorSet? =
            entries.firstOrNull { vectorSet -> vectorSet.folderName == folderName }
    }
}
