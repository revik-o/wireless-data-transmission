package com.revik.wdt.spike.s3.connection

import com.revik.wdt.spike.s3.wire.SpikeContract
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.DataInputStream
import java.io.InputStream
import java.io.OutputStream

class FramedChannel(inputStream: InputStream, outputStream: OutputStream) {
    private val input = DataInputStream(BufferedInputStream(inputStream, INPUT_BUFFER_BYTES))
    private val output = BufferedOutputStream(outputStream, LENGTH_PREFIX_BYTES + SpikeContract.MAXIMUM_NOISE_MESSAGE_BYTES)

    fun writeFrame(frame: ByteArray) {
        require(frame.size <= SpikeContract.MAXIMUM_NOISE_MESSAGE_BYTES) {
            "a frame is at most ${SpikeContract.MAXIMUM_NOISE_MESSAGE_BYTES} bytes"
        }
        output.write(frame.size ushr Byte.SIZE_BITS)
        output.write(frame.size)
        output.write(frame)
        output.flush()
    }

    fun readFrame(): ByteArray {
        val frame = ByteArray(input.readUnsignedShort())
        input.readFully(frame)
        return frame
    }

    private companion object {
        const val LENGTH_PREFIX_BYTES = 2
        const val INPUT_BUFFER_BYTES = 128 * 1024
    }
}
