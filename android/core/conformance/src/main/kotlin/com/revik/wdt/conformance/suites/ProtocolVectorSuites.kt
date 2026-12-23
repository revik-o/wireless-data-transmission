package com.revik.wdt.conformance.suites

object ProtocolVectorSuites {
    fun run(): List<VectorSuiteReport> =
        RecordVectorSuite.run() + ConnectionIntentVectorSuite.run() + PairingVectorSuite.run()
}
