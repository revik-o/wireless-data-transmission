package com.revik.wdt.protocol

import java.lang.reflect.Modifier
import kotlin.test.Test
import kotlin.test.assertEquals

class ProtocolConstantsTest {
    @Test
    fun `every limit has the value of the specification`() {
        assertEquals(expectedLimits, constantsOf(ProtocolLimits::class.java))
    }

    @Test
    fun `every timeout has the value of the specification`() {
        assertEquals(expectedTimeouts, constantsOf(ProtocolTimeouts::class.java))
    }

    private fun constantsOf(holder: Class<*>): Map<String, Long> =
        holder.declaredFields
            .filter { field -> Modifier.isStatic(field.modifiers) && field.type != holder }
            .associate { field -> field.name to (field.get(null) as Number).toLong() }

    private val expectedLimits =
        mapOf<String, Long>(
            "MINIMUM_CONTROL_JSON_BYTES" to 2,
            "MAXIMUM_CONTROL_JSON_BYTES" to 65_518,
            "MAXIMUM_JSON_NESTING_DEPTH" to 8,
            "MAXIMUM_JSON_INTEGER" to 9_007_199_254_740_991,
            "MAXIMUM_RECORD_PLAINTEXT_BYTES" to 65_519,
            "MINIMUM_TRANSPORT_FRAME_BYTES" to 17,
            "MAXIMUM_TRANSPORT_FRAME_BYTES" to 65_535,
            "CHUNK_SIZE_BYTES" to 8_388_608,
            "MAXIMUM_CHUNKS_PER_ENTRY" to 1_073_741_824,
            "MAXIMUM_CHUNK_INDEX" to 1_073_741_823,
            "MAXIMUM_ENTRIES_PER_TRANSFER" to 10_000_000,
            "MAXIMUM_ENTRY_INDEX" to 9_999_999,
            "MAXIMUM_CONNECTION_INTENT_BYTES" to 256,
            "MAXIMUM_PAIRING_URI_BYTES" to 512,
            "MAXIMUM_FIRST_RECORD_BYTES" to 4_096,
            "MAXIMUM_DEVICE_NAME_CODE_POINTS" to 64,
            "MAXIMUM_DISCOVERY_PAYLOAD_BYTES" to 1_200,
            "MAXIMUM_DISCOVERY_PEERS" to 256,
            "MAXIMUM_DISCOVERY_PEERS_PER_SOURCE_ADDRESS" to 4,
            "MAXIMUM_DISCOVERY_REPLIES_PER_SECOND" to 20,
            "MAXIMUM_DISCOVERY_REPLIES_PER_SOURCE_ADDRESS_PER_SECOND" to 1,
            "MISSED_ANNOUNCEMENTS_BEFORE_STALE" to 3,
            "MAXIMUM_CAPABILITIES" to 32,
            "MAXIMUM_OFFER_ITEMS" to 10_000,
            "MAXIMUM_LISTED_OFFER_ITEMS" to 100,
            "MAXIMUM_CLIPBOARD_FILE_ITEM_COUNT" to 10_000,
            "MAXIMUM_LISTED_CLIPBOARD_FILE_ITEMS" to 20,
            "MAXIMUM_OFFER_TITLE_BYTES" to 256,
            "MAXIMUM_MANIFEST_BATCH_ENTRIES" to 500,
            "MAXIMUM_ENTRY_BATCH_ENTRIES" to 64,
            "MAXIMUM_PARALLEL_STREAMS" to 4,
            "INITIAL_PARALLEL_STREAMS" to 2,
            "MAXIMUM_UNTRUSTED_PARALLEL_STREAMS" to 1,
            "STREAM_STALLS_BEFORE_CLOSE" to 3,
            "STREAM_GROWTH_MINIMUM_GAIN_PERCENT" to 15,
            "MAXIMUM_ACKNOWLEDGEMENT_BATCH_CHUNKS" to 32,
            "MAXIMUM_ACKNOWLEDGEMENTS_PER_BATCH" to 32,
            "MAXIMUM_CHUNK_RANGES_PER_ACKNOWLEDGEMENT" to 32,
            "MAXIMUM_ACKNOWLEDGEMENT_BATCH_BYTES" to 16_777_216,
            "MAXIMUM_UNACKNOWLEDGED_CHUNKS_PER_STREAM" to 64,
            "MAXIMUM_UNACKNOWLEDGED_BYTES_PER_STREAM" to 33_554_432,
            "MAXIMUM_SESSIONS_PER_PEER" to 8,
            "MAXIMUM_REQUESTS_PER_UNKNOWN_DEVICE_PER_MINUTE" to 3,
            "MAXIMUM_REQUESTS_FROM_UNKNOWN_DEVICES_PER_MINUTE" to 10,
            "MAXIMUM_NEW_CONNECTIONS_PER_SOURCE_ADDRESS" to 10,
            "MAXIMUM_PENDING_HANDSHAKES_PER_SOURCE_ADDRESS" to 4,
            "MAXIMUM_PENDING_HANDSHAKES" to 16,
            "MAXIMUM_UNKNOWN_SESSIONS" to 4,
            "MAXIMUM_UNKNOWN_SESSIONS_PER_DEVICE" to 1,
            "FIRST_HANDSHAKE_MESSAGE_BYTES" to 32,
            "SECOND_HANDSHAKE_MESSAGE_BYTES" to 96,
            "MINIMUM_THIRD_HANDSHAKE_MESSAGE_BYTES" to 65,
            "MAXIMUM_THIRD_HANDSHAKE_MESSAGE_BYTES" to 320,
            "MAXIMUM_PAUSE_MESSAGES_PER_MINUTE" to 60,
            "MAXIMUM_CHUNK_FAILURES" to 3,
            "MAXIMUM_ENTRY_RESTARTS" to 3,
            "MAXIMUM_SOURCE_READ_RETRIES" to 3,
            "RECONNECT_BACKOFF_JITTER_PERCENT" to 20,
            "MAXIMUM_STORAGE_COMMIT_RETRIES" to 90,
            "MAXIMUM_CLIPBOARD_IMAGE_BYTES" to 16_777_216,
            "MAXIMUM_CLIPBOARD_FILES_BYTES" to 1_073_741_824,
            "MAXIMUM_CLIPBOARD_FILES_ENTRIES" to 10_000,
            "MAXIMUM_CLIPBOARD_REQUESTS_PER_MINUTE" to 10,
            "MAXIMUM_PHONE_ALERTS_PER_COMPUTER" to 50,
            "MAXIMUM_PATH_BYTES" to 4_096,
            "MAXIMUM_PATH_COMPONENTS" to 128,
            "MAXIMUM_PATH_COMPONENT_BYTES" to 255,
            "MAXIMUM_VERSION_TEXT_BYTES" to 64,
            "MAXIMUM_DETAIL_BYTES" to 1_024,
            "MAXIMUM_PERSON_TEXT_BYTES" to 256,
            "MAXIMUM_CALL_REPLY_BYTES" to 1_024,
            "MAXIMUM_PHONE_MESSAGE_TEXT_BYTES" to 16_384,
            "MAXIMUM_CONTACT_PHOTO_CHARACTERS" to 43_692,
            "FREE_SPACE_RESERVE_BYTES" to 134_217_728,
        )

    private val expectedTimeouts =
        mapOf<String, Long>(
            "HANDSHAKE_PHASE_MILLISECONDS" to 10_000,
            "HANDSHAKE_FRAME_MILLISECONDS" to 5_000,
            "CLOSING_WAIT_MILLISECONDS" to 5_000,
            "READING_AFTER_WRITER_FAILURE_MILLISECONDS" to 5_000,
            "UNKNOWN_SESSION_BINDING_MILLISECONDS" to 10_000,
            "PAIRING_TOKEN_MILLISECONDS" to 120_000,
            "PAIRING_ATTEMPT_MILLISECONDS" to 120_000,
            "OFFER_DECISION_MILLISECONDS" to 120_000,
            "TRANSFER_PING_MILLISECONDS" to 15_000,
            "IDLE_PING_MILLISECONDS" to 30_000,
            "TRANSFER_SILENCE_MILLISECONDS" to 60_000,
            "IDLE_SILENCE_MILLISECONDS" to 120_000,
            "WRITE_STALL_MILLISECONDS" to 60_000,
            "STREAM_PROGRESS_MILLISECONDS" to 30_000,
            "CONNECT_ATTEMPT_MILLISECONDS" to 5_000,
            "MINIMUM_RECONNECT_BACKOFF_MILLISECONDS" to 1_000,
            "MAXIMUM_RECONNECT_BACKOFF_MILLISECONDS" to 30_000,
            "RECONNECT_BACKOFF_RESET_MILLISECONDS" to 60_000,
            "TIMED_RECONNECT_WINDOW_MILLISECONDS" to 900_000,
            "RESUME_RETENTION_MILLISECONDS" to 900_000,
            "RETENTION_JOURNAL_MILLISECONDS" to 60_000,
            "OUTCOME_RECORD_MILLISECONDS" to 604_800_000,
            "SOURCE_READ_RETRY_MILLISECONDS" to 10_000,
            "ACKNOWLEDGEMENT_BATCH_MILLISECONDS" to 250,
            "ENTRY_BATCH_MILLISECONDS" to 250,
            "STREAM_GROWTH_WINDOW_MILLISECONDS" to 4_000,
            "DISCOVERY_STARTUP_ANNOUNCE_MILLISECONDS" to 3_000,
            "DISCOVERY_STARTUP_PERIOD_MILLISECONDS" to 15_000,
            "DISCOVERY_ANNOUNCE_MILLISECONDS" to 10_000,
            "CONNECTION_RATE_WINDOW_MILLISECONDS" to 10_000,
            "CLIPBOARD_FILES_OFFER_MILLISECONDS" to 30_000,
            "PHONE_ALERT_RETENTION_MILLISECONDS" to 600_000,
            "STORAGE_CHECK_MILLISECONDS" to 10_000,
            "STORAGE_COMMIT_RETRY_MILLISECONDS" to 10_000,
            "FINAL_MOVE_RETRY_MILLISECONDS" to 15_000,
        )
}
