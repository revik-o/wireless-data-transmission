package com.revik.wdt.spike.s3.device

import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s3.measure.FileFlushBenchmark
import com.revik.wdt.spike.s3.measure.PrimitiveBenchmark
import kotlin.test.Test
import kotlin.test.assertTrue

class PrimitiveBenchmarkTest {
    @Test
    fun measuresCipherAndHashThroughput() {
        val result = PrimitiveBenchmark().run()

        MeasurementReport.record("primitives", result.toJsonLine())
        assertTrue(result.blake3MebibytesPerSecond > 0)
    }

    @Test
    fun measuresFlushCostOnAppStorage() {
        val directory = InstrumentationRegistry.getInstrumentation().targetContext.filesDir
        val benchmark = FileFlushBenchmark(directory)
        val cases = listOf(Pair(1, 0), Pair(1, 1), Pair(1, 8), Pair(8, 0), Pair(8, 1))

        cases.forEach { (writeMebibytes, syncEveryWrites) ->
            val result = benchmark.run(TOTAL_MEBIBYTES, writeMebibytes, syncEveryWrites)
            MeasurementReport.record("flush", result.toJsonLine())
            assertTrue(result.wallMilliseconds > 0)
        }
    }

    private companion object {
        const val TOTAL_MEBIBYTES = 64
    }
}
