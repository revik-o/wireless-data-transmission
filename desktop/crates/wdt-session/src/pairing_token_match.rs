use std::hint::black_box;

use wdt_protocol::PairingToken;

pub(crate) struct PairingTokenMatch;

impl PairingTokenMatch {
    pub(crate) fn matches(expected: &PairingToken, presented: Option<&PairingToken>) -> bool {
        let Some(presented) = presented else {
            return false;
        };
        let (expected_bytes, presented_bytes) = (expected.as_text().as_bytes(), presented.as_text().as_bytes());
        let difference = expected_bytes
            .iter()
            .zip(presented_bytes)
            .fold(0_u8, |difference, (expected_byte, presented_byte)| {
                black_box(difference | (expected_byte ^ presented_byte))
            });
        difference == 0 && expected_bytes.len() == presented_bytes.len()
    }
}

#[cfg(test)]
mod tests {
    use wdt_protocol::PairingToken;

    use super::PairingTokenMatch;

    fn token(text: &str) -> PairingToken {
        PairingToken::new(text.to_owned()).unwrap()
    }

    #[test]
    fn matches_only_the_same_token() {
        let shown = token("JBSWY3DPEHPK3PXPJBSWY3DPEE");

        assert!(PairingTokenMatch::matches(
            &shown,
            Some(&token("JBSWY3DPEHPK3PXPJBSWY3DPEE"))
        ));
        assert!(!PairingTokenMatch::matches(
            &shown,
            Some(&token("JBSWY3DPEHPK3PXPJBSWY3DPEA"))
        ));
        assert!(!PairingTokenMatch::matches(&shown, None));
    }
}
