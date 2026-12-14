package com.revik.wdt.spike.s1.verification

fun main() {
    NoiseVectorSuite.RESOURCE_NAMES.forEach { resourceName -> println(NoiseVectorSuite.run(resourceName)) }
    PrimitiveVectorSuite.runAll().forEach { line -> println(line) }
    println(Blake3VectorSuite.run())
    val classLoaderReport = ClassLoaderReport.generate()
    classLoaderReport.lines.forEach { line -> println(line) }
    println("all-bouncycastle-classes-from-application ${classLoaderReport.allFromApplication}")
    ThroughputReport().generateLines().forEach { line -> println(line) }
}
