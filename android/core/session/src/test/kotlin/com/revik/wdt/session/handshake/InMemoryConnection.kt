package com.revik.wdt.session.handshake

import com.revik.wdt.session.ByteConnection
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.locks.ReentrantLock
import kotlin.concurrent.withLock

internal const val GUARD_SECONDS = 60L

internal val firedPipeGuards = AtomicInteger()

internal class BytePipe(
    private val capacityBytes: Int,
) {
    private val lock = ReentrantLock()
    private val changed = lock.newCondition()
    private val buffered = ArrayDeque<Byte>()
    private var isEnded = false
    private var waitingReaderCount = 0
    val unreadCount: Int get() = lock.withLock { buffered.size }

    fun read(
        target: ByteArray,
        offset: Int,
        length: Int,
        requireOpen: () -> Unit,
    ): Int =
        lock.withLock {
            waitingReaderCount++
            changed.signalAll()
            awaitUntil {
                requireOpen()
                buffered.isNotEmpty() || isEnded
            }
            waitingReaderCount--
            val count = minOf(length, buffered.size)
            repeat(count) { index -> target[offset + index] = buffered.removeFirst() }
            changed.signalAll()
            if (count == 0) -1 else count
        }

    fun write(
        bytes: ByteArray,
        requireOpen: () -> Unit,
    ) = lock.withLock {
        bytes.forEach { byte ->
            awaitUntil {
                requireOpen()
                buffered.size < capacityBytes
            }
            buffered.addLast(byte)
            changed.signalAll()
        }
    }

    fun end() =
        lock.withLock {
            isEnded = true
            changed.signalAll()
        }

    fun wake() = lock.withLock { changed.signalAll() }

    fun awaitWaitingReader() = lock.withLock { awaitUntil { waitingReaderCount > 0 && buffered.isEmpty() } }

    fun awaitFull() = lock.withLock { awaitUntil { buffered.size >= capacityBytes } }

    private fun awaitUntil(isReached: () -> Boolean) {
        while (!isReached()) {
            val hasMoved = changed.await(GUARD_SECONDS, TimeUnit.SECONDS)
            if (!hasMoved) firedPipeGuards.incrementAndGet()
            check(hasMoved) { "the pipe did not move" }
        }
    }
}

internal class InMemoryConnection private constructor(
    private val incoming: BytePipe,
    private val outgoing: BytePipe,
) : ByteConnection {
    @Volatile
    var ending: String? = null
        private set
    var isOutputEnded = false
        private set
    var afterWrite: () -> Unit = {}
    var readFailure: Throwable? = null

    @Volatile
    var writeFailure: IOException? = null
    var abortFailure: Throwable? = null
    var closeFailsFromCall = Int.MAX_VALUE
    private val closeCalls = AtomicInteger()
    var beforeAbort: () -> Unit = {}
    val readingThreads: MutableSet<String> = ConcurrentHashMap.newKeySet()
    val writingThreads: MutableSet<String> = ConcurrentHashMap.newKeySet()
    private val ended = CountDownLatch(1)
    val unreadCount: Int get() = incoming.unreadCount

    override fun read(
        target: ByteArray,
        offset: Int,
        length: Int,
    ): Int {
        readingThreads.add(Thread.currentThread().name)
        readFailure?.let { failure -> throw failure }
        return incoming.read(target, offset, length, ::requireOpen)
    }

    override fun write(bytes: ByteArray) {
        writingThreads.add(Thread.currentThread().name)
        requireOpen()
        writeFailure?.let { failure -> throw failure }
        outgoing.write(bytes, ::requireOpen)
        afterWrite()
    }

    override fun endOutput() {
        isOutputEnded = true
        outgoing.end()
    }

    override fun close() {
        if (closeCalls.incrementAndGet() >= closeFailsFromCall) throw IOException("cannot close")
        finish("closed")
    }

    override fun abortAndUnblockWithoutThrowing() {
        abortFailure?.let { failure -> throw failure }
        beforeAbort()
        finish("aborted")
    }

    fun awaitEnding(): String? {
        check(ended.await(GUARD_SECONDS, TimeUnit.SECONDS)) { "the connection did not end" }
        return ending
    }

    fun awaitOtherSideWaiting() = outgoing.awaitWaitingReader()

    fun awaitOtherSideBlockedWriting() = incoming.awaitFull()

    @Synchronized
    private fun finish(how: String) {
        if (ending != null) return
        ending = how
        outgoing.end()
        outgoing.wake()
        incoming.wake()
        ended.countDown()
    }

    private fun requireOpen() {
        if (ending != null) throw IOException("the connection is $ending")
    }

    companion object {
        fun pair(capacityBytes: Int): Pair<InMemoryConnection, InMemoryConnection> {
            val forward = BytePipe(capacityBytes)
            val backward = BytePipe(Int.MAX_VALUE)
            return InMemoryConnection(backward, forward) to InMemoryConnection(forward, backward)
        }
    }
}
