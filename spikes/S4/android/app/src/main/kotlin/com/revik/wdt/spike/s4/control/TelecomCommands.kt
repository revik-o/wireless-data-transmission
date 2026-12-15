package com.revik.wdt.spike.s4.control

import android.content.Context
import android.os.Build
import android.telecom.TelecomManager

@Suppress("DEPRECATION")
class TelecomCommands(
    private val context: Context,
) {
    fun acceptRingingCall(): CommandOutcome =
        invoke(Build.VERSION_CODES.O) { telecomManager ->
            telecomManager.acceptRingingCall()
            "void"
        }

    fun endCall(): CommandOutcome =
        invoke(Build.VERSION_CODES.P) { telecomManager -> telecomManager.endCall().toString() }

    fun silenceRinger(): CommandOutcome =
        invoke(Build.VERSION_CODES.M) { telecomManager ->
            telecomManager.silenceRinger()
            "void"
        }

    private fun invoke(
        minimumSdk: Int,
        action: (TelecomManager) -> String,
    ): CommandOutcome {
        if (Build.VERSION.SDK_INT < minimumSdk) {
            return CommandOutcome.NotAvailable("needs API $minimumSdk, running ${Build.VERSION.SDK_INT}")
        }
        val telecomManager = context.getSystemService(Context.TELECOM_SERVICE) as TelecomManager
        return CommandOutcome.capture { action(telecomManager) }
    }
}
