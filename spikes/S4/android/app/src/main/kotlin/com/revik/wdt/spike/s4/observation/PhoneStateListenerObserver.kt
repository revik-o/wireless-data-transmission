package com.revik.wdt.spike.s4.observation

import android.telephony.PhoneStateListener
import android.telephony.TelephonyManager

@Suppress("DEPRECATION")
class PhoneStateListenerObserver(
    private val telephonyManager: TelephonyManager,
) : CallObserver {
    override val source = CallObservationSource.PHONE_STATE_LISTENER

    private var listener: PhoneStateListener? = null

    override fun start(): String {
        val created =
            object : PhoneStateListener() {
                @Deprecated("Deprecated in Java")
                override fun onCallStateChanged(
                    state: Int,
                    phoneNumber: String?,
                ) {
                    CallObservationLog.recordObservation(
                        CallObservation(source, CallState.fromTelephonyConstant(state), phoneNumber),
                    )
                }
            }
        telephonyManager.listen(created, PhoneStateListener.LISTEN_CALL_STATE)
        listener = created
        return CallObserver.REGISTERED_OUTCOME
    }

    override fun stop() {
        listener?.let { registered -> telephonyManager.listen(registered, PhoneStateListener.LISTEN_NONE) }
        listener = null
    }
}
