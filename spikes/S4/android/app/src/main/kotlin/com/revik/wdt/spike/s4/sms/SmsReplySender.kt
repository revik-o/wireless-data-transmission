package com.revik.wdt.spike.s4.sms

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.telephony.SmsManager
import java.util.concurrent.CountDownLatch
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.TimeUnit

class SmsReplySender(
    private val context: Context,
) {
    fun sendAndAwaitReport(
        destinationNumber: String,
        text: String,
        timeoutMilliseconds: Long,
    ): SmsReplyOutcome {
        val reportLatch = CountDownLatch(1)
        val reportedResultCode = AtomicInteger(Int.MIN_VALUE)
        val receiver =
            object : BroadcastReceiver() {
                override fun onReceive(
                    receivedContext: Context,
                    intent: Intent,
                ) {
                    reportedResultCode.set(resultCode)
                    reportLatch.countDown()
                }
            }
        registerReceiver(receiver)
        try {
            val sentIntent = PendingIntent.getBroadcast(context, 0, createReportIntent(), pendingIntentFlags())
            obtainSmsManager().sendTextMessage(destinationNumber, null, text, sentIntent, null)
            val reported = reportLatch.await(timeoutMilliseconds, TimeUnit.MILLISECONDS)
            return if (reported) SmsReplyOutcome.Reported(reportedResultCode.get()) else SmsReplyOutcome.NoReport
        } catch (exception: Exception) {
            return SmsReplyOutcome.Threw(exception.javaClass.name, exception.message)
        } finally {
            context.unregisterReceiver(receiver)
        }
    }

    private fun createReportIntent(): Intent = Intent(REPORT_ACTION).setPackage(context.packageName)

    private fun pendingIntentFlags(): Int =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) PendingIntent.FLAG_IMMUTABLE else 0

    private fun registerReceiver(receiver: BroadcastReceiver) {
        val filter = IntentFilter(REPORT_ACTION)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            context.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            context.registerReceiver(receiver, filter)
        }
    }

    @Suppress("DEPRECATION")
    private fun obtainSmsManager(): SmsManager =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            context.getSystemService(SmsManager::class.java)
        } else {
            SmsManager.getDefault()
        }

    companion object {
        const val REPORT_ACTION = "com.revik_o.wdt.spike.s4.SMS_REPORT"
    }
}
