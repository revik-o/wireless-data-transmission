package com.revik.wdt.spike.s4.support

import android.content.pm.PackageManager
import androidx.test.platform.app.InstrumentationRegistry

object HeldPermissions {
    const val READ_PHONE_STATE = "android.permission.READ_PHONE_STATE"
    const val READ_CALL_LOG = "android.permission.READ_CALL_LOG"
    const val READ_CONTACTS = "android.permission.READ_CONTACTS"
    const val ANSWER_PHONE_CALLS = "android.permission.ANSWER_PHONE_CALLS"
    const val SEND_SMS = "android.permission.SEND_SMS"

    fun isHeld(permission: String): Boolean {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        return context.packageManager.checkPermission(permission, context.packageName) == PackageManager.PERMISSION_GRANTED
    }
}
