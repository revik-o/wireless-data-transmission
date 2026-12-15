package com.revik.wdt.spike.s3.wire

class AcknowledgementWindow(private val maximumUnacknowledgedBatches: Int) {
    private var sentBatches = 0L
    private var acknowledgedBatches = 0L

    val isFull: Boolean
        get() = unacknowledgedBatches >= maximumUnacknowledgedBatches

    val hasUnacknowledgedBatches: Boolean
        get() = unacknowledgedBatches > 0

    val nextAcknowledgedBatch: Long
        get() = acknowledgedBatches

    private val unacknowledgedBatches: Long
        get() = sentBatches - acknowledgedBatches

    fun recordBatchSent() {
        sentBatches += 1
    }

    fun recordBatchAcknowledged() {
        acknowledgedBatches += 1
    }
}
