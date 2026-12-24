package com.revik.wdt.protocol

import com.sun.management.ThreadMXBean
import java.lang.management.ManagementFactory

internal fun allocatedBytesBy(action: () -> Unit): Long {
    val threads = ManagementFactory.getThreadMXBean() as ThreadMXBean
    action()
    val before = threads.currentThreadAllocatedBytes
    action()
    return threads.currentThreadAllocatedBytes - before
}
