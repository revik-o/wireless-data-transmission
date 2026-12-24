package com.revik.wdt.conformance.suites

object ProtocolVectorSuites {
    val typesNotYetDecoded: List<String> get() = ControlMessageVectorSuite.typesNotYetDecoded

    fun run(): List<VectorSuiteReport> =
        RecordVectorSuite.run() +
            ConnectionIntentVectorSuite.run() +
            PairingVectorSuite.run() +
            ControlMessageVectorSuite.run() +
            FirstRecordVectorSuite.report() +
            DiscoveryVectorSuite.run() +
            ResumeReportVectorSuite.report() +
            PathRulesVectorSuite.report()
}
