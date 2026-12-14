package com.revik.wdt.spike.s1.device

import android.os.Bundle
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry

object DeviceLog {
    private const val TAG = "S1"
    private const val STREAM_KEY = "stream"
    private const val REPORT_STATUS_CODE = 0

    fun line(text: String) {
        Log.i(TAG, text)
        val status = Bundle()
        status.putString(STREAM_KEY, text + "\n")
        InstrumentationRegistry.getInstrumentation().sendStatus(REPORT_STATUS_CODE, status)
    }
}
