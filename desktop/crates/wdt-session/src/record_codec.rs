use wdt_crypto::TransportCipher;
use wdt_protocol::{ControlMessage, ErrorCode, Record};

use crate::SessionError;

pub struct RecordCodec;

impl RecordCodec {
    pub fn seal(cipher: &mut TransportCipher, record: &Record) -> Result<Vec<u8>, SessionError> {
        let plaintext = record.encode().map_err(|_| SessionError::EncodingFailed)?;
        Ok(cipher.seal(&plaintext)?)
    }

    pub fn open(cipher: &mut TransportCipher, frame: &[u8]) -> Result<Record, SessionError> {
        let plaintext = cipher.open(frame)?;
        Record::decode(&plaintext).map_err(|_| SessionError::ProtocolViolation)
    }

    pub fn control_record(message: &ControlMessage) -> Result<Record, SessionError> {
        let body = message.encode().map_err(|_| SessionError::EncodingFailed)?;
        Ok(Record::ControlMessage { body })
    }

    pub fn error_record(code: ErrorCode) -> Result<Record, SessionError> {
        Self::control_record(&ControlMessage::Error(
            wdt_protocol::Error::builder().code(code).build(),
        ))
    }
}

#[cfg(test)]
mod tests {
    use wdt_crypto::{CryptoError, TransportCipher};
    use wdt_protocol::{ControlMessage, ErrorCode, PairingResult, Record};

    use super::RecordCodec;
    use crate::{SessionError, TransportFailure};

    fn cipher_pair() -> (TransportCipher, TransportCipher) {
        let (initiator_keys, responder_keys) = crate::test_support::finished_sessions();
        (initiator_keys.0, responder_keys.1)
    }

    #[test]
    fn a_sealed_error_record_opens_as_the_same_error() {
        let (mut sender, mut receiver) = cipher_pair();

        let frame = RecordCodec::seal(
            &mut sender,
            &RecordCodec::error_record(ErrorCode::UntrustedPeer).unwrap(),
        )
        .unwrap();

        let Record::ControlMessage { body } = RecordCodec::open(&mut receiver, &frame).unwrap() else {
            panic!("not a control message");
        };
        assert!(matches!(
            ControlMessage::decode(&body).unwrap(),
            ControlMessage::Error(error) if error.code == ErrorCode::UntrustedPeer
        ));
    }

    #[test]
    fn a_frame_that_fails_to_decrypt_is_a_protocol_violation_and_disables_the_cipher() {
        let (mut sender, mut receiver) = cipher_pair();
        let mut frame = RecordCodec::seal(&mut sender, &Record::Ping).unwrap();
        frame[0] ^= 1;

        assert!(matches!(
            RecordCodec::open(&mut receiver, &frame),
            Err(SessionError::ProtocolViolation)
        ));
        assert!(matches!(
            receiver.open(&frame),
            Err(CryptoError::TransportCipherDisabled)
        ));
    }

    #[test]
    fn what_cannot_be_encoded_is_a_local_failure_that_uses_no_nonce() {
        let (mut sender, mut receiver) = cipher_pair();
        let broken = ControlMessage::PairingResult(PairingResult {
            trusted: false,
            failure_reason: None,
        });

        assert!(matches!(
            RecordCodec::control_record(&broken),
            Err(SessionError::EncodingFailed)
        ));
        assert!(matches!(
            RecordCodec::seal(&mut sender, &Record::ControlMessage { body: Vec::new() }),
            Err(SessionError::EncodingFailed)
        ));
        assert_eq!(
            SessionError::EncodingFailed.transport_failure(),
            TransportFailure::Unexpected
        );
        let frame = RecordCodec::seal(&mut sender, &Record::Ping).unwrap();
        assert_eq!(RecordCodec::open(&mut receiver, &frame).unwrap(), Record::Ping);
    }

    #[test]
    fn an_unknown_record_type_is_a_protocol_violation() {
        let (mut sender, mut receiver) = cipher_pair();
        let frame = sender.seal(&[0x7f, 1]).unwrap();

        assert!(matches!(
            RecordCodec::open(&mut receiver, &frame),
            Err(SessionError::ProtocolViolation)
        ));
    }
}
