package com.revik.wdt.spike.s2

import android.content.Context
import android.net.wifi.WifiManager

class MulticastLockHolder(context: Context) {
    private val multicastLock = (context.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager)
        .createMulticastLock(LOCK_TAG)
        .apply { setReferenceCounted(false) }

    val isHeld: Boolean
        get() = multicastLock.isHeld

    fun acquire() = multicastLock.acquire()

    fun release() {
        if (multicastLock.isHeld) {
            multicastLock.release()
        }
    }

    companion object {
        private const val LOCK_TAG = "wdt-spike-s2"
    }
}
