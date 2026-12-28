use std::net::Ipv4Addr;

pub struct ProtocolLimits;

impl ProtocolLimits {
    pub const CHUNK_SIZE_BYTES: u64 = 8_388_608;
    pub const DISCOVERY_PORT: u16 = 47_001;
    pub const DISCOVERY_MULTICAST_GROUP: Ipv4Addr = Ipv4Addr::new(239, 255, 47, 1);
    pub const MAXIMUM_JSON_INTEGER: u64 = (1 << 53) - 1;
    pub const MAXIMUM_JSON_NESTING_DEPTH: usize = 8;
    pub const MINIMUM_CONTROL_JSON_BYTES: usize = 2;
    pub const MAXIMUM_CONTROL_JSON_BYTES: usize = 65_518;
    pub const MAXIMUM_DISCOVERY_PAYLOAD_BYTES: usize = 1_200;
    pub const MAXIMUM_FIRST_RECORD_BYTES: usize = 4_096;
    pub const MAXIMUM_CAPABILITIES: usize = 32;
    pub const MAXIMUM_CAPABILITY_CHARACTERS: usize = 64;
    pub const MAXIMUM_DEVICE_NAME_CODE_POINTS: usize = 64;
    pub const MAXIMUM_VERSION_TEXT_BYTES: usize = 64;
    pub const MAXIMUM_PROTOCOL_VERSION: u64 = 255;
    pub const MAXIMUM_TCP_PORT: u64 = 65_535;
    pub const MAXIMUM_CHUNK_INDEX: u64 = (1 << 30) - 1;
    pub const MAXIMUM_UNSIGNED_THIRTY_TWO_BIT_INTEGER: u64 = 4_294_967_295;
    pub const MAXIMUM_BATTERY_PERCENT: u64 = 100;
    pub const MAXIMUM_OFFER_ITEM_COUNT: u64 = 10_000;
    pub const MAXIMUM_LISTED_OFFER_ITEMS: usize = 100;
    pub const MAXIMUM_ITEM_INDEX: u64 = Self::MAXIMUM_OFFER_ITEM_COUNT - 1;
    pub const MAXIMUM_ENTRIES_PER_TRANSFER: u64 = 10_000_000;
    pub const MAXIMUM_ENTRY_INDEX: u64 = Self::MAXIMUM_ENTRIES_PER_TRANSFER - 1;
    pub const MAXIMUM_MANIFEST_BATCH_ENTRIES: usize = 500;
    pub const MAXIMUM_BATCH_ENTRIES: usize = 64;
    pub const MAXIMUM_ACKNOWLEDGEMENTS_PER_BATCH: usize = 32;
    pub const MAXIMUM_CHUNK_RANGES_PER_ACKNOWLEDGEMENT: usize = 32;
    pub const MAXIMUM_ENTRY_RESTARTS: u64 = 3;
    pub const MAXIMUM_PARALLEL_STREAMS: u64 = 4;
    pub const MAXIMUM_CLOSING_CONNECTIONS_OF_UNKNOWN_DEVICES: usize = 8;
    pub const CONTROL_STREAM_INDEX: u64 = 0;
    pub const MAXIMUM_TRANSFER_STREAM_INDEX: u64 = Self::MAXIMUM_PARALLEL_STREAMS - 1;
    pub const MAXIMUM_CALL_COMMANDS: usize = 3;
    pub const MAXIMUM_PATH_BYTES: usize = 4_096;
    pub const MAXIMUM_PATH_COMPONENT_BYTES: usize = 255;
    pub const MAXIMUM_PATH_COMPONENTS: usize = 128;
    pub const MAXIMUM_PERSON_TEXT_BYTES: usize = 256;
    pub const MAXIMUM_TRANSFER_TITLE_BYTES: usize = 256;
    pub const MAXIMUM_DETAIL_BYTES: usize = 1_024;
    pub const MAXIMUM_CALL_REPLY_BYTES: usize = 1_024;
    pub const MAXIMUM_PHONE_MESSAGE_TEXT_BYTES: usize = 16_384;
    pub const MAXIMUM_CONTACT_PHOTO_BASE64_CHARACTERS: usize = 43_692;
    pub const MAXIMUM_QR_URI_BYTES: usize = 512;
    pub const MINIMUM_TRANSPORT_FRAME_BYTES: usize = 17;
    pub const MAXIMUM_FIRST_RECORD_FRAME_BYTES: usize =
        Self::MAXIMUM_FIRST_RECORD_BYTES + Self::MINIMUM_TRANSPORT_FRAME_BYTES;
    pub const MAXIMUM_TRANSPORT_FRAME_BYTES: usize = 65_535;
    pub const MAXIMUM_RECORD_PLAINTEXT_BYTES: usize = 65_519;
    pub const MAXIMUM_DATA_SEGMENT_PAYLOAD_BYTES: usize = 65_506;
    pub const CHUNK_END_BODY_BYTES: usize = 44;
    pub const MAXIMUM_CLIPBOARD_FILE_ITEM_COUNT: u64 = 10_000;
    pub const MAXIMUM_LISTED_CLIPBOARD_FILE_ITEMS: usize = 20;
    pub const CLIPBOARD_IMAGE_MAXIMUM_BYTES: u64 = 16_777_216;
    pub const CLIPBOARD_FILES_MAXIMUM_BYTES: u64 = 1_073_741_824;
    pub const CLIPBOARD_FILES_MAXIMUM_ENTRIES: u64 = 10_000;
    pub const FREE_SPACE_RESERVE_BYTES: u64 = 134_217_728;
}

#[cfg(test)]
mod tests {
    use super::ProtocolLimits;

    #[test]
    fn chunk_size_is_eight_mebibytes() {
        assert_eq!(ProtocolLimits::CHUNK_SIZE_BYTES, 8 * 1024 * 1024);
    }

    #[test]
    fn discovery_group_is_a_multicast_address() {
        assert!(ProtocolLimits::DISCOVERY_MULTICAST_GROUP.is_multicast());
    }

    #[test]
    fn maximum_json_integer_is_two_to_the_fifty_third_minus_one() {
        assert_eq!(ProtocolLimits::MAXIMUM_JSON_INTEGER, 9_007_199_254_740_991);
    }

    #[test]
    fn largest_record_is_the_type_byte_plus_the_noise_plaintext_room() {
        assert_eq!(ProtocolLimits::MAXIMUM_RECORD_PLAINTEXT_BYTES, 65_535 - 16);
        assert_eq!(ProtocolLimits::MAXIMUM_DATA_SEGMENT_PAYLOAD_BYTES, 65_519 - 1 - 12);
        assert_eq!(ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES, 65_519 - 1);
    }
}
