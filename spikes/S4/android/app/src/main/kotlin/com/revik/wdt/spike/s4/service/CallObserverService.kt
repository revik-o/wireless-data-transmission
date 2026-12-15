package com.revik.wdt.spike.s4.service

import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import com.revik.wdt.spike.s4.observation.CallObserverHost

class CallObserverService : Service() {
    private var host: CallObserverHost? = null

    override fun onCreate() {
        super.onCreate()
        val notification = ObserverNotificationFactory(this).create()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIFICATION_IDENTIFIER, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        } else {
            startForeground(NOTIFICATION_IDENTIFIER, notification)
        }
        host = CallObserverHost(applicationContext).also { createdHost -> createdHost.start() }
    }

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startIdentifier: Int,
    ): Int = START_NOT_STICKY

    override fun onDestroy() {
        host?.stop()
        host = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        private const val NOTIFICATION_IDENTIFIER = 4401

        fun start(context: Context) {
            val intent = Intent(context, CallObserverService::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, CallObserverService::class.java))
        }
    }
}
