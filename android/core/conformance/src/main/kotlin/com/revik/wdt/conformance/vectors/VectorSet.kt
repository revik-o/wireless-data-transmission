package com.revik.wdt.conformance.vectors

enum class VectorSet(
    val folderName: String,
    val loader: VectorLoader,
) {
    DIGESTS("digests", DigestVectorCase),
    DISCOVERY("discovery", DiscoveryVectorCase),
    MESSAGES("messages", MessageVectorCase),
    NOISE("noise", NoiseVectorCase),
    PATHS("paths", PathVectorCase),
    QR("qr", QrVectorCase),
    RECORDS("records", RecordVectorCase),
    RELIABILITY("reliability", ReliabilityVector),
    RESUME("resume", ResumeVectorCase),
    SAS("sas", SasVectorCase),
    SCENARIOS("scenarios", ScenarioVectorCase),
    TEXT("text", TextVectorCase),
    TRACE("trace", TraceVectorCase),
    ;

    companion object {
        fun forFolder(folderName: String): VectorSet? =
            entries.firstOrNull { vectorSet -> vectorSet.folderName == folderName }
    }
}
