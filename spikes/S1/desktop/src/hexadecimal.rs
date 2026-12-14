use crate::error::SpikeError;

pub fn encode_lowercase(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn decode(text: &str) -> Result<Vec<u8>, SpikeError> {
    if !text.len().is_multiple_of(2) || !text.is_ascii() {
        return Err(SpikeError::InvalidHexadecimal);
    }
    (0..text.len())
        .step_by(2)
        .map(|offset| {
            u8::from_str_radix(&text[offset..offset + 2], 16)
                .map_err(|_| SpikeError::InvalidHexadecimal)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_lowercase_with_leading_zeros() {
        assert_eq!(encode_lowercase(&[0x00, 0x0a, 0xff]), "000aff");
    }

    #[test]
    fn decodes_what_it_encodes() {
        let original = [1u8, 2, 254, 255];

        let decoded = decode(&encode_lowercase(&original)).unwrap();

        assert_eq!(decoded, original);
    }

    #[test]
    fn rejects_odd_length_text() {
        assert!(matches!(decode("abc"), Err(SpikeError::InvalidHexadecimal)));
    }

    #[test]
    fn rejects_non_hexadecimal_characters() {
        assert!(matches!(decode("zz"), Err(SpikeError::InvalidHexadecimal)));
    }
}
