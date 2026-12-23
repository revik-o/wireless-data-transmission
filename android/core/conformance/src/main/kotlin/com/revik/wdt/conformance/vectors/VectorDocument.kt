package com.revik.wdt.conformance.vectors

interface VectorDocument {
    val header: VectorFileHeader
    val caseCount: Int
}
