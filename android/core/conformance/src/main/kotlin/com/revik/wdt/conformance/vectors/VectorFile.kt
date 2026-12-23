package com.revik.wdt.conformance.vectors

class VectorFile<C>(
    override val header: VectorFileHeader,
    val cases: List<C>,
) : VectorDocument {
    override val caseCount: Int get() = cases.size
}
