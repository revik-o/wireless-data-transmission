package com.revik.wdt.spike.s4.support

import android.content.ContentProviderOperation
import android.content.ContentUris
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.provider.ContactsContract
import java.io.ByteArrayOutputStream

class ContactFixture(
    private val context: Context,
) {
    private var rawContactIdentifier: Long = -1

    fun insert(
        displayName: String,
        phoneNumber: String,
    ) {
        val operations = ArrayList<ContentProviderOperation>()
        operations.add(
            ContentProviderOperation.newInsert(ContactsContract.RawContacts.CONTENT_URI)
                .withValue(ContactsContract.RawContacts.ACCOUNT_TYPE, null)
                .withValue(ContactsContract.RawContacts.ACCOUNT_NAME, null)
                .build(),
        )
        operations.add(dataInsert(ContactsContract.CommonDataKinds.StructuredName.CONTENT_ITEM_TYPE)
            .withValue(ContactsContract.CommonDataKinds.StructuredName.DISPLAY_NAME, displayName)
            .build())
        operations.add(dataInsert(ContactsContract.CommonDataKinds.Phone.CONTENT_ITEM_TYPE)
            .withValue(ContactsContract.CommonDataKinds.Phone.NUMBER, phoneNumber)
            .withValue(ContactsContract.CommonDataKinds.Phone.TYPE, ContactsContract.CommonDataKinds.Phone.TYPE_MOBILE)
            .build())
        operations.add(dataInsert(ContactsContract.CommonDataKinds.Photo.CONTENT_ITEM_TYPE)
            .withValue(ContactsContract.CommonDataKinds.Photo.PHOTO, createPhotoBytes())
            .build())
        val results = context.contentResolver.applyBatch(ContactsContract.AUTHORITY, operations)
        rawContactIdentifier = ContentUris.parseId(checkNotNull(results[0].uri))
    }

    fun delete() {
        if (rawContactIdentifier < 0) {
            return
        }
        val uri =
            ContentUris.withAppendedId(ContactsContract.RawContacts.CONTENT_URI, rawContactIdentifier).buildUpon()
                .appendQueryParameter(ContactsContract.CALLER_IS_SYNCADAPTER, "true")
                .build()
        context.contentResolver.delete(uri, null, null)
        rawContactIdentifier = -1
    }

    private fun dataInsert(mimeType: String): ContentProviderOperation.Builder =
        ContentProviderOperation.newInsert(ContactsContract.Data.CONTENT_URI)
            .withValueBackReference(ContactsContract.Data.RAW_CONTACT_ID, 0)
            .withValue(ContactsContract.Data.MIMETYPE, mimeType)

    private fun createPhotoBytes(): ByteArray {
        val bitmap = Bitmap.createBitmap(PHOTO_SIDE_PIXELS, PHOTO_SIDE_PIXELS, Bitmap.Config.ARGB_8888)
        bitmap.eraseColor(Color.MAGENTA)
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, PHOTO_QUALITY, stream)
        return stream.toByteArray()
    }

    companion object {
        private const val PHOTO_SIDE_PIXELS = 96
        private const val PHOTO_QUALITY = 100
    }
}
