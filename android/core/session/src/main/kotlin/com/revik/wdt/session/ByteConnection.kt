package com.revik.wdt.session

import java.io.Closeable
import java.io.IOException

interface ByteConnection : Closeable {
    @Throws(IOException::class)
    fun read(
        target: ByteArray,
        offset: Int,
        length: Int,
    ): Int

    @Throws(IOException::class)
    fun write(bytes: ByteArray)

    @Throws(IOException::class)
    fun endOutput()

    fun abortAndUnblockWithoutThrowing()
}
