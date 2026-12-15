package com.revik.wdt.spike.s4.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

class ObserverNotificationFactory(
    private val context: Context,
) {
    @Suppress("DEPRECATION")
    fun create(): Notification {
        val builder =
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                registerChannel()
                Notification.Builder(context, CHANNEL_IDENTIFIER)
            } else {
                Notification.Builder(context)
            }
        return builder
            .setSmallIcon(android.R.drawable.sym_call_incoming)
            .setContentTitle("WDT spike S4")
            .setContentText("Observing call state")
            .build()
    }

    private fun registerChannel() {
        val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val channel =
            NotificationChannel(CHANNEL_IDENTIFIER, "Call observer", NotificationManager.IMPORTANCE_LOW)
        notificationManager.createNotificationChannel(channel)
    }

    companion object {
        const val CHANNEL_IDENTIFIER = "call-observer"
    }
}
