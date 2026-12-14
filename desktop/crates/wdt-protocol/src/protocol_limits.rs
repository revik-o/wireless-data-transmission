use std::net::Ipv4Addr;

pub struct ProtocolLimits;

impl ProtocolLimits {
    pub const CHUNK_SIZE_BYTES: u64 = 8_388_608;
    pub const DISCOVERY_PORT: u16 = 47_001;
    pub const DISCOVERY_MULTICAST_GROUP: Ipv4Addr = Ipv4Addr::new(239, 255, 47, 1);
    pub const MAXIMUM_JSON_INTEGER: u64 = (1 << 53) - 1;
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
}
