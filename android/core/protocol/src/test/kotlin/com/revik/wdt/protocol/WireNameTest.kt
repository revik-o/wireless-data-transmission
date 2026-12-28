package com.revik.wdt.protocol

import com.revik.wdt.protocol.device.Capability
import com.revik.wdt.protocol.device.DeviceKind
import com.revik.wdt.protocol.device.Platform
import com.revik.wdt.protocol.discovery.DatagramKind
import com.revik.wdt.protocol.discovery.NetworkMedium
import com.revik.wdt.protocol.discovery.WifiBand
import com.revik.wdt.protocol.message.CallCommandName
import com.revik.wdt.protocol.message.CallCommandOutcome
import com.revik.wdt.protocol.message.CallState
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.message.PairingFailureReason
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.protocol.transfer.ClipboardContentKind
import com.revik.wdt.protocol.transfer.EntryKind
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.TransferCancelReason
import com.revik.wdt.protocol.transfer.TransferDecisionKind
import com.revik.wdt.protocol.transfer.TransferPauseReason
import kotlin.test.Test
import kotlin.test.assertEquals

class WireNameTest {
    @Test
    fun `device and discovery values have the names of the specification`() {
        assertNames("phone tablet laptop desktop", DeviceKind.entries)
        assertNames("android windows linux", Platform.entries)
        assertNames("transfer clipboard presence callEvents callAudioHandsFree messageEvents", Capability.entries)
        assertNames("everyone trustedOnly hidden", DeviceVisibility.entries)
        assertNames("wifi ethernet unknown", NetworkMedium.entries)
        assertNames("2.4GHz 5GHz 6GHz", WifiBand.entries)
        assertEquals(listOf<Byte>(1, 2, 3, 4), DatagramKind.entries.map { kind -> kind.code })
    }

    @Test
    fun `message values have the names of the specification`() {
        assertNames("ringing active held ended missed", CallState.entries)
        assertNames("answer decline replyWithMessage", CallCommandName.entries)
        assertNames("done unsupported failed", CallCommandOutcome.entries)
        assertNames("busy pairingRejected sasMismatch cancelled pairingTimedOut", PairingFailureReason.entries)
    }

    @Test
    fun `transfer values have the names of the specification`() {
        assertNames("accepted declined busy insufficientStorage", TransferDecisionKind.entries)
        assertNames("userRequested insufficientStorage storageUnavailable", TransferPauseReason.entries)
        assertNames(
            "userRequested superseded limitExceeded clipboardItemUnavailable clipboardSyncDisabled",
            TransferCancelReason.entries,
        )
        assertNames("none image files", ClipboardContentKind.entries)
        assertNames("file folder", ItemKind.entries)
        assertNames("file directory", EntryKind.entries)
    }

    @Test
    fun `message types have the names of the specification`() {
        assertNames(
            "error deviceHello pairingRequest pairingConfirmation pairingResult " +
                "sasCommitment sasNonce sasReveal " +
                "transferOffer transferDecision manifestBatch chunkAcknowledgementBatch chunkRejection " +
                "entryEndBatch entryCompletionBatch " +
                "entryRestart entryRestartRequest entryUnavailable transferPause transferContinue " +
                "transferResumeRequest resumeState transferCancel transferCompleted clipboardItem " +
                "clipboardFilesRequest presenceStatus callStateChanged callCommand callCommandResult " +
                "phoneAlertState phoneAlertSubscription phoneMessage phoneAlertAcknowledgement capabilitiesUpdate",
            ControlMessageType.entries,
        )
    }

    private fun assertNames(
        expectedNames: String,
        values: List<WireNamed>,
    ) = assertEquals(expectedNames.split(' '), values.map { value -> value.wireName })
}
