package com.revik.wdt.protocol.message

internal const val SAMPLE_IDENTIFIER = "a3f5c1d2-7e8b-4a9c-8d0e-2f3a4b5c6d7e"

internal val canonicalBodies =
    listOf(
        """{"type":"error","code":"busy","transferIdentifier":"$SAMPLE_IDENTIFIER","detail":"d"}""",
        """{"type":"deviceHello","deviceName":"N","deviceKind":"tablet","platform":"windows",""" +
            """"operatingSystemVersion":"11","applicationVersion":"2.1.3",""" +
            """"capabilities":["callAudioHandsFree","messageEvents"],""" +
            """"protocolVersion":7,"maximumParallelStreams":3}""",
        """{"type":"capabilitiesUpdate","capabilities":["clipboard","messageEvents"]}""",
        """{"type":"presenceStatus","visibility":"trustedOnly","batteryPercent":42,"charging":true}""",
        body("callCommand", """"callIdentifier":"$SAMPLE_IDENTIFIER","command":"decline""""),
        body(
            "callCommandResult",
            """"callIdentifier":"$SAMPLE_IDENTIFIER","command":"replyWithMessage"""",
            """"outcome":"unsupported","detail":"d"""",
        ),
        body(
            "callStateChanged",
            """"callIdentifier":"$SAMPLE_IDENTIFIER","callState":"held","phoneNumber":"2"""",
            """"contactDisplayName":"C","contactPhotoJpegBase64":"abcd"""",
            """"startedAtEpochMilliseconds":1766400000001""",
        ),
        body(
            "phoneAlertState",
            """"callEventsShared":true,"messageEventsShared":false""",
            """"callCommandsAllowed":["answer","decline","replyWithMessage"]""",
        ),
        body(
            "phoneMessage",
            """"messageIdentifier":"$SAMPLE_IDENTIFIER","senderAddress":"Bank"""",
            """"contactDisplayName":"C","messageText":"two words","textTruncated":true""",
            """"receivedAtEpochMilliseconds":1766400000002""",
        ),
    ) + transferBodies + entryBodies

internal fun deviceHelloBody(
    deviceName: String? = quoted("Vector"),
    operatingSystemVersion: String = quoted("13"),
    applicationVersion: String = quoted("2.0.0"),
    protocolVersion: String = "1",
    capabilities: String = "[]",
) = body(
    "deviceHello",
    deviceName?.let { name -> """"deviceName":$name""" },
    """"deviceKind":"phone","platform":"android"""",
    """"operatingSystemVersion":$operatingSystemVersion""",
    """"applicationVersion":$applicationVersion""",
    """"protocolVersion":$protocolVersion""",
    """"capabilities":$capabilities,"maximumParallelStreams":4""",
)

internal fun callStateBody(extraMembers: String) =
    body(
        "callStateChanged",
        """"callIdentifier":"$SAMPLE_IDENTIFIER","callState":"ringing"""",
        """"startedAtEpochMilliseconds":1""",
        extraMembers,
    )

internal fun quoted(text: String) = """"$text""""

internal fun body(
    type: String,
    vararg members: String?,
): String = (listOf(""""type":"$type"""") + members.filterNotNull()).joinToString(",", "{", "}")

private const val IDENTIFIER_MEMBER = """"transferIdentifier":"$SAMPLE_IDENTIFIER""""

internal val transferBodies
    get() =
        listOf(
            body(
                "transferOffer",
                IDENTIFIER_MEMBER,
                """"title":"T","itemCount":2,"items":[""" +
                    """{"itemIndex":0,"displayName":"a","itemKind":"folder","sizeBytes":7,"entryCountEstimate":8},""" +
                    """{"itemIndex":1,"displayName":"b","itemKind":"file"}]""",
                """"totalBytesEstimate":9,"totalEntryCountEstimate":10,"manifestStreaming":true""",
                """"clipboardContentKind":"none","sentAtEpochMilliseconds":11""",
            ),
            body(
                "transferDecision",
                IDENTIFIER_MEMBER,
                """"decision":"insufficientStorage","trustSender":false""",
                """"maximumParallelStreams":2,"requiredBytes":12,"availableBytes":13""",
            ),
            body(
                "manifestBatch",
                IDENTIFIER_MEMBER,
                """"entries":[{"entryIndex":4,"itemIndex":1,"relativePath":"d","entryKind":"directory",""" +
                    """"sizeBytes":0,"modifiedAtEpochMilliseconds":14},{"entryIndex":5,"itemIndex":2,""" +
                    """"relativePath":"d/f","entryKind":"file","sizeBytes":15,"modifiedAtEpochMilliseconds":16}]""",
                """"manifestComplete":false""",
            ),
            body(
                "resumeState",
                IDENTIFIER_MEMBER,
                """"manifestEntryCount":20,"completedEntryIndexRanges":[[0,1],[5,6]]""",
                """"failedEntryIndexRanges":[[2,2]],"partialEntries":[""" +
                    """{"entryIndex":3,"restartCount":1,"verifiedChunkIndexRanges":[[0,4],[6,7]]},""" +
                    """{"entryIndex":9,"restartCount":3,"verifiedChunkIndexRanges":[]}]""",
                """"resumeStateComplete":false""",
            ),
            body("transferPause", IDENTIFIER_MEMBER, """"reason":"storageUnavailable""""),
            body("transferContinue", IDENTIFIER_MEMBER),
            body("transferResumeRequest", IDENTIFIER_MEMBER),
            body("transferCancel", IDENTIFIER_MEMBER, """"reason":"superseded""""),
            body(
                "transferCompleted",
                IDENTIFIER_MEMBER,
                """"verifiedEntryCount":17,"failedEntryCount":18,"receivedBytes":19""",
            ),
        )
