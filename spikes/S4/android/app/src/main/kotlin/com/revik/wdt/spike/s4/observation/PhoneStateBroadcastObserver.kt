package com.revik.wdt.spike.s4.observation

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.telephony.TelephonyManager

@Suppress("DEPRECATION")
class PhoneStateBroadcastObserver(
    private val context: Context,
) : CallObserver {
    override val source = CallObservationSource.PHONE_STATE_BROADCAST

    private val receiver =
        object : BroadcastReceiver() {
            override fun onReceive(
                receivedContext: Context,
                intent: Intent,
            ) {
                val state = CallState.fromBroadcastExtra(intent.getStringExtra(TelephonyManager.EXTRA_STATE))
                val number = intent.getStringExtra(TelephonyManager.EXTRA_INCOMING_NUMBER)
                CallObservationLog.recordObservation(CallObservation(source, state, number))
            }
        }

    override fun start(): String {
        val filter = IntentFilter(TelephonyManager.ACTION_PHONE_STATE_CHANGED)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            context.registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED)
        } else {
            context.registerReceiver(receiver, filter)
        }
        return CallObserver.REGISTERED_OUTCOME
    }

    override fun stop() {
        context.unregisterReceiver(receiver)
    }
}
