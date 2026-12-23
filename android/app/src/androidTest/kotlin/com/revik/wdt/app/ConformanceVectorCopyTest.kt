package com.revik.wdt.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import com.revik.wdt.conformance.vectors.VectorCopySelfCheck
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ConformanceVectorCopyTest {
    @Test
    fun everyVectorFileInTheTestApkLoadsWithTheNewestProtocolRevisionAndItsCaseCount() {
        val problems = VectorCopySelfCheck().problems()

        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
