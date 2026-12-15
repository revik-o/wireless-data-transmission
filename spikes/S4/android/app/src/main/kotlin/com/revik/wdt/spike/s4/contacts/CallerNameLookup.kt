package com.revik.wdt.spike.s4.contacts

import android.content.Context
import android.net.Uri
import android.provider.ContactsContract.PhoneLookup

class CallerNameLookup(
    private val context: Context,
) {
    fun lookup(phoneNumber: String): CallerLookupOutcome =
        try {
            queryContact(phoneNumber)
        } catch (exception: Exception) {
            CallerLookupOutcome.Failed(exception.javaClass.name, exception.message)
        }

    private fun queryContact(phoneNumber: String): CallerLookupOutcome {
        val uri = Uri.withAppendedPath(PhoneLookup.CONTENT_FILTER_URI, Uri.encode(phoneNumber))
        val projection = arrayOf(PhoneLookup.DISPLAY_NAME, PhoneLookup.PHOTO_THUMBNAIL_URI)
        val cursor =
            context.contentResolver.query(uri, projection, null, null, null)
                ?: return CallerLookupOutcome.Failed("NullCursor", "query returned null")
        return cursor.use { openCursor ->
            if (!openCursor.moveToFirst()) {
                CallerLookupOutcome.NotFound
            } else {
                val photoUri = openCursor.getString(1)
                CallerLookupOutcome.Found(openCursor.getString(0), photoUri, readPhotoByteCount(photoUri))
            }
        }
    }

    private fun readPhotoByteCount(photoUri: String?): Int {
        if (photoUri == null) {
            return 0
        }
        val stream = context.contentResolver.openInputStream(Uri.parse(photoUri)) ?: return 0
        return stream.use { openStream -> openStream.readBytes().size }
    }
}
