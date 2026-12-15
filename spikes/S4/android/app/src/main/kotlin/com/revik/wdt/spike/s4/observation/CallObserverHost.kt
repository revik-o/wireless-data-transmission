package com.revik.wdt.spike.s4.observation

import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.telephony.TelephonyManager
import java.util.concurrent.Executor

class CallObserverHost(
    private val context: Context,
) {
    private val observers: List<CallObserver> = createObservers()
    private val startedObservers = ArrayList<CallObserver>()

    fun start() {
        observers.forEach { observer ->
            val outcome =
                try {
                    val startedOutcome = observer.start()
                    startedObservers.add(observer)
                    startedOutcome
                } catch (exception: Exception) {
                    "${exception.javaClass.simpleName}: ${exception.message}"
                }
            CallObservationLog.recordRegistration(observer.source, outcome)
        }
    }

    fun stop() {
        startedObservers.forEach { observer -> observer.stop() }
        startedObservers.clear()
    }

    private fun createObservers(): List<CallObserver> {
        val telephonyManager = context.getSystemService(Context.TELEPHONY_SERVICE) as TelephonyManager
        val mainHandler = Handler(Looper.getMainLooper())
        val mainExecutor = Executor { runnable -> mainHandler.post(runnable) }
        val created = ArrayList<CallObserver>()
        created.add(PhoneStateListenerObserver(telephonyManager))
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            created.add(TelephonyCallbackObserver(telephonyManager, mainExecutor))
        }
        created.add(PhoneStateBroadcastObserver(context))
        return created
    }

    companion object {
        fun expectedRegistrationCount(): Int = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) 3 else 2
    }
}
