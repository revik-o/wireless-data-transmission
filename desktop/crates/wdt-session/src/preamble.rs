use crate::{HandshakeFailureKind, SessionError};

pub(crate) const PREAMBLE_LENGTH: usize = 8;
const MAGIC: [u8; 4] = *b"WDT2";
const STATUS_OK: u8 = 0;
const STATUS_VERSION_UNSUPPORTED: u8 = 1;
const STATUS_BUSY: u8 = 2;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum PreambleStatus {
    Ok,
    VersionUnsupported,
    Busy,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, bon::Builder)]
pub(crate) struct ResponderAnswer {
    pub(crate) bytes: [u8; PREAMBLE_LENGTH],
    pub(crate) status: PreambleStatus,
    pub(crate) selected_version: u8,
}

pub(crate) struct Preamble;

impl Preamble {
    pub(crate) const HIGHEST_VERSION: u8 = 1;

    pub(crate) fn initiator_bytes() -> [u8; PREAMBLE_LENGTH] {
        [MAGIC[0], MAGIC[1], MAGIC[2], MAGIC[3], Self::HIGHEST_VERSION, 0, 0, 0]
    }

    pub(crate) fn answer(
        initiator: [u8; PREAMBLE_LENGTH],
        is_busy: bool,
    ) -> Result<ResponderAnswer, HandshakeFailureKind> {
        if initiator[..4] != MAGIC || initiator[5..] != [0, 0, 0] {
            return Err(HandshakeFailureKind::PreambleInvalid);
        }
        let (status, status_byte, selected_version) = match initiator[4] {
            0 => (PreambleStatus::VersionUnsupported, STATUS_VERSION_UNSUPPORTED, 0),
            _ if is_busy => (PreambleStatus::Busy, STATUS_BUSY, 0),
            highest => (PreambleStatus::Ok, STATUS_OK, highest.min(Self::HIGHEST_VERSION)),
        };
        Ok(ResponderAnswer::builder()
            .bytes([
                MAGIC[0],
                MAGIC[1],
                MAGIC[2],
                MAGIC[3],
                selected_version,
                status_byte,
                0,
                0,
            ])
            .status(status)
            .selected_version(selected_version)
            .build())
    }

    pub(crate) fn read_answer(answer: [u8; PREAMBLE_LENGTH], highest_version: u8) -> Result<u8, SessionError> {
        let invalid = SessionError::Handshake(HandshakeFailureKind::PreambleInvalid);
        if answer[..4] != MAGIC || answer[6..] != [0, 0] {
            return Err(invalid);
        }
        let selected_version = answer[4];
        match answer[5] {
            STATUS_OK if (1..=highest_version).contains(&selected_version) => Ok(selected_version),
            STATUS_VERSION_UNSUPPORTED => Err(SessionError::VersionUnsupported),
            STATUS_BUSY => Err(SessionError::PeerBusy),
            _ => Err(invalid),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{PREAMBLE_LENGTH, Preamble, PreambleStatus};
    use crate::{HandshakeFailureKind, SessionError};

    fn answer_of(highest_version: u8, is_busy: bool) -> super::ResponderAnswer {
        let mut initiator = Preamble::initiator_bytes();
        initiator[4] = highest_version;
        Preamble::answer(initiator, is_busy).unwrap()
    }

    #[test]
    fn the_initiator_announces_version_one() {
        assert_eq!(Preamble::initiator_bytes(), *b"WDT2\x01\0\0\0");
    }

    #[test]
    fn selects_the_lower_of_the_two_highest_versions() {
        assert_eq!(answer_of(255, false).bytes, *b"WDT2\x01\0\0\0");
        assert_eq!(answer_of(1, false).selected_version, 1);
    }

    #[test]
    fn an_initiator_without_a_version_gets_status_one_and_a_busy_responder_status_two() {
        assert_eq!(answer_of(0, false).bytes, *b"WDT2\0\x01\0\0");
        assert_eq!(answer_of(1, true).status, PreambleStatus::Busy);
        assert_eq!(answer_of(1, true).bytes, *b"WDT2\0\x02\0\0");
    }

    #[test]
    fn refuses_wrong_magic_and_non_zero_reserved_bytes_without_an_answer() {
        for position in [0, 5, 6, 7] {
            let mut initiator = Preamble::initiator_bytes();
            initiator[position] = 9;
            assert_eq!(
                Preamble::answer(initiator, false),
                Err(HandshakeFailureKind::PreambleInvalid)
            );
        }
    }

    #[test]
    fn the_initiator_ignores_the_version_byte_of_a_refusal_and_rejects_reserved_status_bytes() {
        let read = |bytes: &[u8; PREAMBLE_LENGTH]| Preamble::read_answer(*bytes, 1);

        assert!(matches!(
            read(b"WDT2\x07\x01\0\0"),
            Err(SessionError::VersionUnsupported)
        ));
        assert!(matches!(read(b"WDT2\x07\x02\0\0"), Err(SessionError::PeerBusy)));
        assert!(matches!(read(b"WDT2\x01\x03\0\0"), Err(SessionError::Handshake(_))));
        assert!(matches!(read(b"WDT2\x02\0\0\0"), Err(SessionError::Handshake(_))));
        assert!(matches!(read(b"WDT2\0\0\0\0"), Err(SessionError::Handshake(_))));
        assert_eq!(read(b"WDT2\x01\0\0\0").unwrap(), 1);
    }
}
