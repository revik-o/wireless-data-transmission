package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.clipboard.ClipboardContent
import com.revik.wdt.protocol.clipboard.ClipboardFileItem
import com.revik.wdt.protocol.message.ClipboardFilesRequest
import com.revik.wdt.protocol.message.ClipboardItem
import com.revik.wdt.protocol.message.ClipboardMessage

internal fun clipboardFields(message: ClipboardMessage): Map<String, Any?> =
    present("clipboardItemIdentifier" to message.clipboardItemIdentifier.text) +
        when (message) {
            is ClipboardItem -> {
                present(
                    "contentKind" to message.content.kind.wireName,
                    "createdAtEpochMilliseconds" to message.createdAtEpochMilliseconds,
                    "sourceDeviceName" to message.sourceDeviceName,
                ) + contentFields(message.content)
            }

            is ClipboardFilesRequest -> {
                present("transferIdentifier" to message.transferIdentifier.text)
            }
        }

private fun contentFields(content: ClipboardContent): Map<String, Any?> =
    when (content) {
        is ClipboardContent.Text -> {
            present("text" to content.text)
        }

        is ClipboardContent.Link -> {
            present("text" to content.address)
        }

        is ClipboardContent.Files -> {
            present(
                "fileItemCount" to content.fileItemCount,
                "fileItems" to content.fileItems.map { item -> fileItemFields(item) },
            )
        }
    }

private fun fileItemFields(item: ClipboardFileItem): Map<String, Any?> =
    present(
        "displayName" to item.displayName.text,
        "itemKind" to item.itemKind.wireName,
        "sizeBytes" to item.sizeBytes,
    )
