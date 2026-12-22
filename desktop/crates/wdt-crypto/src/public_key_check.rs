use crate::hostile_key_failure::HostileKeyKind;
use crate::noise_handshake_parameters::KEY_LENGTH;

const HIGH_BIT_MASK: u8 = 0x80;
const LOWEST_PRIME_BYTE: u8 = 0xed;
const HIGHEST_PRIME_BYTE: u8 = 0x7f;

pub struct PublicKeyCheck;

impl PublicKeyCheck {
    pub fn ensure_canonical(public_key: &[u8]) -> Result<(), HostileKeyKind> {
        let Some(last_byte) = public_key.last().copied() else {
            return Err(HostileKeyKind::NonCanonical);
        };
        if public_key.len() != KEY_LENGTH || last_byte & HIGH_BIT_MASK != 0 {
            return Err(HostileKeyKind::NonCanonical);
        }
        let middle_bytes_are_maximal = public_key[1..KEY_LENGTH - 1].iter().all(|byte| *byte == 0xff);
        let is_prime_or_above =
            last_byte == HIGHEST_PRIME_BYTE && middle_bytes_are_maximal && public_key[0] >= LOWEST_PRIME_BYTE;
        if is_prime_or_above {
            return Err(HostileKeyKind::NonCanonical);
        }
        Ok(())
    }

    pub fn ensure_not_all_zero(shared_secret: &[u8]) -> Result<(), HostileKeyKind> {
        let accumulated_bits = shared_secret.iter().fold(0_u8, |accumulated, byte| accumulated | byte);
        if accumulated_bits == 0 {
            return Err(HostileKeyKind::LowOrder);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::PublicKeyCheck;
    use crate::hostile_key_failure::HostileKeyKind;

    fn key_with(first: u8, middle: u8, last: u8) -> [u8; 32] {
        let mut key = [middle; 32];
        key[0] = first;
        key[31] = last;
        key
    }

    #[test]
    fn rejects_a_key_with_bit_255_set() {
        assert_eq!(
            PublicKeyCheck::ensure_canonical(&key_with(1, 0, 0x80)),
            Err(HostileKeyKind::NonCanonical)
        );
    }

    #[test]
    fn rejects_the_prime_and_values_above_the_prime() {
        assert!(PublicKeyCheck::ensure_canonical(&key_with(0xed, 0xff, 0x7f)).is_err());
        assert!(PublicKeyCheck::ensure_canonical(&key_with(0xff, 0xff, 0x7f)).is_err());
    }

    #[test]
    fn accepts_the_value_just_below_the_prime() {
        assert!(PublicKeyCheck::ensure_canonical(&key_with(0xec, 0xff, 0x7f)).is_ok());
    }

    #[test]
    fn rejects_a_key_of_the_wrong_length() {
        assert!(PublicKeyCheck::ensure_canonical(&[1; 31]).is_err());
        assert!(PublicKeyCheck::ensure_canonical(&[]).is_err());
    }

    #[test]
    fn rejects_an_all_zero_shared_secret_and_accepts_any_other() {
        assert_eq!(
            PublicKeyCheck::ensure_not_all_zero(&[0; 32]),
            Err(HostileKeyKind::LowOrder)
        );
        let mut almost_zero = [0; 32];
        almost_zero[17] = 1;
        assert!(PublicKeyCheck::ensure_not_all_zero(&almost_zero).is_ok());
    }
}
