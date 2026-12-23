SAFE_INTEGER_MAXIMUM = 2**53 - 1
CONTROL_JSON_MAXIMUM_BYTES = 65518
FIRST_RECORD_MAXIMUM_BYTES = 4096
CONNECTION_INTENT_MAXIMUM_BYTES = 256
DISCOVERY_PAYLOAD_MINIMUM_BYTES = 2
DISCOVERY_PAYLOAD_MAXIMUM_BYTES = 1200
MAXIMUM_NESTING_DEPTH = 8
CHUNK_BYTES = 8388608
IMAGE_CLIPBOARD_MAXIMUM_BYTES = 16 * 1024 * 1024
FILES_CLIPBOARD_MAXIMUM_BYTES = 1024 * 1024 * 1024
FILES_CLIPBOARD_MAXIMUM_ENTRIES = 10000
KNOWN_CAPABILITIES = ("transfer", "clipboard", "presence", "callEvents", "callAudioHandsFree", "messageEvents")
NON_MESSAGE_SCHEMAS = (
    "common.schema.json",
    "control-message.schema.json",
    "connection-intent.schema.json",
    "discovery-payload.schema.json",
    "trace-event.schema.json",
)
