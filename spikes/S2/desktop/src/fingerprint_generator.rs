use std::collections::hash_map::RandomState;
use std::hash::{BuildHasher, Hasher};

pub fn random_fingerprint() -> String {
    let mut hasher = RandomState::new().build_hasher();
    hasher.write_u32(std::process::id());
    format!("{:016x}", hasher.finish())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn generates_sixteen_lowercase_hexadecimal_digits() {
        let fingerprint = random_fingerprint();
        assert_eq!(fingerprint.len(), 16);
        assert!(
            fingerprint
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        );
    }

    #[test]
    fn generates_different_fingerprints_on_each_call() {
        assert_ne!(random_fingerprint(), random_fingerprint());
    }
}
