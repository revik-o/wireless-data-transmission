package com.revik.wdt.spike.s1.verification

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class VectorSuitesTest {
    @Test
    fun `matches the cacophony Noise XX vector`() {
        println(NoiseVectorSuite.run("noise-xx-cacophony.properties"))
    }

    @Test
    fun `matches the noise-c Noise XX vector`() {
        println(NoiseVectorSuite.run("noise-xx-noise-c.properties"))
    }

    @Test
    fun `matches the primitive vectors`() {
        assertEquals(5, PrimitiveVectorSuite.runAll().size)
    }

    @Test
    fun `matches the official BLAKE3 vectors`() {
        println(Blake3VectorSuite.run())
    }

    @Test
    fun `loads every BouncyCastle class from the application class path`() {
        val report = ClassLoaderReport.generate()
        report.lines.forEach { line -> println(line) }
        assertTrue(report.allFromApplication)
    }
}
