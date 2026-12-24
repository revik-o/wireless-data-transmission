package com.revik.wdt.conformance.suites

object ProtocolVectorSuites {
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
