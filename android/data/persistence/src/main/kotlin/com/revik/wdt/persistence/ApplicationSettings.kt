package com.revik.wdt.persistence

import android.content.SharedPreferences

class ApplicationSettings(
    private val sharedPreferences: SharedPreferences,
) {
    var deviceName: String?
        get() = sharedPreferences.getString(DEVICE_NAME_KEY, null)
        set(value) {
            sharedPreferences.edit().putString(DEVICE_NAME_KEY, value).apply()
        }

    private companion object {
        const val DEVICE_NAME_KEY = "deviceName"
    }
}
