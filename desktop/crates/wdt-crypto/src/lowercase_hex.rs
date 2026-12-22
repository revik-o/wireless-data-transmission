use std::fmt::Write;

pub struct LowercaseHex;

impl LowercaseHex {
    pub fn encode(bytes: &[u8]) -> String {
        bytes
            .iter()
            .fold(String::with_capacity(bytes.len() * 2), |mut text, byte| {
                let _ = write!(text, "{byte:02x}");
                text
            })
    }
}

#[cfg(test)]
mod tests {
    use super::LowercaseHex;

    #[test]
    fn writes_two_lowercase_characters_per_byte() {
        assert_eq!(LowercaseHex::encode(&[0x00, 0x0a, 0xff]), "000aff");
    }
}
