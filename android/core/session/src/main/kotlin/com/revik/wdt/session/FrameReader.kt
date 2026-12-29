package com.revik.wdt.session

private const val LENGTH_BYTES = 2
private const val BYTE_MASK = 0xFF

internal fun framed(body: ByteArray): ByteArray =
    byteArrayOf((body.size ushr Byte.SIZE_BITS).toByte(), body.size.toByte()) + body

internal class FrameReader(
    private val connection: ByteConnection,
    private val afterEachRead: () -> Unit,
) {
    fun readFrame(
        allowedLengths: IntRange,
        rejection: SessionFailure,
    ): ByteArray {
        val header = readExactly(LENGTH_BYTES)
        val length = (header[0].toInt() and BYTE_MASK shl Byte.SIZE_BITS) or (header[1].toInt() and BYTE_MASK)
        if (length !in allowedLengths) throw SessionException(rejection)
        return readExactly(length)
    }

    fun readExactly(length: Int): ByteArray {
        val target = ByteArray(length)
        var filled = 0
        while (filled < length) {
            val received = connection.read(target, filled, length - filled)
            afterEachRead()
            if (received < 0) throw SessionException(SessionFailure.PeerClosed)
            filled += received
        }
        return target
    }
}
