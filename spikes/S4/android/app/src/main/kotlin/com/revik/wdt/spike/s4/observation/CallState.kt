package com.revik.wdt.spike.s4.observation

import android.telephony.TelephonyManager

enum class CallState {
    IDLE,
    RINGING,
    OFFHOOK,
    UNKNOWN,
    ;

    companion object {
        fun fromTelephonyConstant(telephonyConstant: Int): CallState =
            when (telephonyConstant) {
                TelephonyManager.CALL_STATE_IDLE -> IDLE
                TelephonyManager.CALL_STATE_RINGING -> RINGING
                TelephonyManager.CALL_STATE_OFFHOOK -> OFFHOOK
                else -> UNKNOWN
            }

        fun fromBroadcastExtra(stateText: String?): CallState =
            when (stateText) {
                TelephonyManager.EXTRA_STATE_IDLE -> IDLE
                TelephonyManager.EXTRA_STATE_RINGING -> RINGING
                TelephonyManager.EXTRA_STATE_OFFHOOK -> OFFHOOK
                else -> UNKNOWN
            }
    }
}
