package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader

internal fun MemberReader.entryIndex(): Long = integer("entryIndex", 0..ProtocolLimits.MAXIMUM_ENTRY_INDEX)
