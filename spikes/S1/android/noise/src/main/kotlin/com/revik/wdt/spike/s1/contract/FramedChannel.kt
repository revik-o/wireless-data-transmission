package com.revik.wdt.spike.s1.contract

import java.io.BufferedOutputStream
import java.io.DataInputStream
import java.io.InputStream
import java.io.OutputStream

class FramedChannel(inputStream: InputStream, outputStream: OutputStream) {
    private val input = DataInputStream(inputStream)
    private val output = BufferedOutputStream(outputStream)

    fun writeFrame(frame: ByteArray) {
        require(frame.size <= MAXIMUM_FRAME_BYTES) { "a frame is at most $MAXIMUM_FRAME_BYTES bytes" }
        output.write(frame.size ushr Byte.SIZE_BITS)
        output.write(frame.size)
        output.write(frame)
        output.flush()
    }

    fun readFrame(): ByteArray {
        val frameLength = input.readUnsignedShort()
        val frame = ByteArray(frameLength)
        input.readFully(frame)
        return frame
    }

    private companion object {
        const val MAXIMUM_FRAME_BYTES = 65535
    }
}
