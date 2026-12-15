package com.revik.wdt.spike.s3.session

import com.revik.wdt.spike.s3.measure.CpuUsage

class CompletionMark(private val streamCount: Int) {
    class Snapshot(val nanoseconds: Long, val cpuUsage: CpuUsage)

    private var finishedStreams = 0
    private var snapshot: Snapshot? = null

    @Synchronized
    fun recordStreamFinished() {
        finishedStreams += 1
        if (finishedStreams == streamCount) {
            snapshot = Snapshot(System.nanoTime(), CpuUsage.sample())
        }
    }

    @Synchronized
    fun take(): Snapshot = checkNotNull(snapshot) { "not every stream has finished" }
}
