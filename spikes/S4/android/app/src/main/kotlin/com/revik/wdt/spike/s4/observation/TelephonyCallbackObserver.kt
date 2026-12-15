package com.revik.wdt.spike.s4.observation

import android.annotation.TargetApi
import android.os.Build
import android.telephony.TelephonyCallback
import android.telephony.TelephonyManager
import java.util.concurrent.Executor

@TargetApi(Build.VERSION_CODES.S)
class TelephonyCallbackObserver(
    private val telephonyManager: TelephonyManager,
    private val executor: Executor,
) : CallObserver {
    override val source = CallObservationSource.TELEPHONY_CALLBACK

    private val callback =
        object : TelephonyCallback(), TelephonyCallback.CallStateListener {
            override fun onCallStateChanged(state: Int) {
                CallObservationLog.recordObservation(
                    CallObservation(source, CallState.fromTelephonyConstant(state), null),
                )
            }
        }

    override fun start(): String {
        telephonyManager.registerTelephonyCallback(executor, callback)
        return CallObserver.REGISTERED_OUTCOME
    }

    override fun stop() {
        telephonyManager.unregisterTelephonyCallback(callback)
    }
}
