package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalParsed

sealed interface EntryOutcome : WireNamed {
    class Verified(
        val savedRelativePath: SavedRelativePath?,
    ) : EntryOutcome {
        override val wireName = "verified"
    }

    class Failed(
        val errorCode: ErrorCode,
    ) : EntryOutcome {
        override val wireName = "failed"
    }
}

class EntryCompletion(
    val entryIndex: Long,
    val outcome: EntryOutcome,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("entryIndex", entryIndex)
            .text("outcome", outcome.wireName)
            .choice("errorCode", (outcome as? EntryOutcome.Failed)?.errorCode)
            .text("savedRelativePath", (outcome as? EntryOutcome.Verified)?.savedRelativePath?.textForDisplay())
            .build()

    companion object {
        internal fun read(members: MemberReader): EntryCompletion {
            val outcome =
                when (members.text("outcome")) {
                    "verified" -> readVerified(members)
                    "failed" -> readFailed(members)
                    else -> members.refuse()
                }
            return EntryCompletion(members.entryIndex(), outcome)
        }

        private fun readVerified(members: MemberReader): EntryOutcome {
            members.refuseUnless("errorCode" !in members)
            val savedRelativePath = members.optionalParsed("savedRelativePath", SavedRelativePath.Companion::parse)
            return EntryOutcome.Verified(savedRelativePath)
        }

        private fun readFailed(members: MemberReader): EntryOutcome {
            members.refuseUnless("savedRelativePath" !in members)
            val errorCode = members.choice("errorCode", ErrorCode.entries)
            members.refuseUnless(errorCode.isEntryOutcome)
            return EntryOutcome.Failed(errorCode)
        }
    }
}
