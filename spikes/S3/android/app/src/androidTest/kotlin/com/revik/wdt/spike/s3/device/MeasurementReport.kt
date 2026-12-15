package com.revik.wdt.spike.s3.device

import android.os.Bundle
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry

object MeasurementReport {
    private const val LOG_TAG = "S3"

    fun record(key: String, value: String) {
        Log.i(LOG_TAG, "$key=$value")
        val status = Bundle()
        status.putString(key, value)
        InstrumentationRegistry.getInstrumentation().sendStatus(0, status)
    }

    fun argument(name: String): String =
        checkNotNull(InstrumentationRegistry.getArguments().getString(name)) { "missing instrumentation argument $name" }
}
