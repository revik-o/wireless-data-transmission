use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use tokio::sync::Notify;
use wdt_crypto::SasExchangeSeed;
use wdt_protocol::{ControlMessage, UuidIdentifier};

use crate::{CodeExchangeProgress, DuplicateKey, MessageTransferIdentifier, SessionDisplacement, SessionRegistration};

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) enum Binding {
    Unbound,
    Pairing,
    Transfer(UuidIdentifier),
}

impl Binding {
    pub(crate) fn started_by(message: &ControlMessage) -> Option<Self> {
        match message {
            ControlMessage::PairingRequest(_) => Some(Self::Pairing),
            ControlMessage::TransferOffer(_)
            | ControlMessage::EntryRestart(_)
            | ControlMessage::TransferResumeRequest(_)
            | ControlMessage::TransferCancel(_) => MessageTransferIdentifier::of(message).cloned().map(Self::Transfer),
            _ => None,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum PairingResultDirection {
    Sent,
    Received,
}

struct BindingState {
    binding: Binding,
    registration: Option<SessionRegistration>,
    has_sent_pairing_result: bool,
    has_received_pairing_result: bool,
    code_exchange: CodeExchangeProgress,
}

#[derive(Clone)]
pub(crate) struct SessionBinding {
    state: Arc<Mutex<BindingState>>,
    establishment_key: Option<DuplicateKey>,
    pairing_finished: Arc<Notify>,
}

impl SessionBinding {
    pub(crate) fn new(establishment_key: Option<DuplicateKey>, registration: Option<SessionRegistration>) -> Self {
        let state = BindingState {
            binding: Binding::Unbound,
            registration,
            has_sent_pairing_result: false,
            has_received_pairing_result: false,
            code_exchange: CodeExchangeProgress::default(),
        };
        Self {
            state: Arc::new(Mutex::new(state)),
            establishment_key,
            pairing_finished: Arc::new(Notify::new()),
        }
    }

    pub(crate) fn current(&self) -> Binding {
        self.lock().binding.clone()
    }

    pub(crate) fn bind(&self, binding: Binding) -> Result<(), SessionDisplacement> {
        self.bind_within(&mut self.lock(), binding)
    }

    pub(crate) fn bind_if_unbound(&self, message: &ControlMessage) -> Result<(), SessionDisplacement> {
        let Some(binding) = Binding::started_by(message) else {
            return Ok(());
        };
        let mut state = self.lock();
        if state.binding != Binding::Unbound {
            return Ok(());
        }
        self.bind_within(&mut state, binding)
    }

    fn bind_within(&self, state: &mut BindingState, binding: Binding) -> Result<(), SessionDisplacement> {
        let key = self.key_of(&binding);
        if key != self.key_of(&state.binding)
            && let Some(registration) = &state.registration
        {
            registration.rebind(key)?;
        }
        state.binding = binding;
        Ok(())
    }

    pub(crate) fn record_pairing_result(&self, direction: PairingResultDirection) -> bool {
        let mut state = self.lock();
        match direction {
            PairingResultDirection::Sent => state.has_sent_pairing_result = true,
            PairingResultDirection::Received => state.has_received_pairing_result = true,
        }
        state.has_sent_pairing_result && state.has_received_pairing_result
    }

    pub(crate) fn finish_pairing(&self) {
        self.pairing_finished.notify_one();
    }

    pub(crate) async fn pairing_finished(&self) {
        self.pairing_finished.notified().await;
    }

    pub(crate) fn hold_exchange_seed(&self, seed: SasExchangeSeed) {
        self.lock().code_exchange.hold(seed);
    }

    pub(crate) fn note_message(&self, message: &ControlMessage) {
        self.lock().code_exchange.note(message);
    }

    pub(crate) fn advance_code_exchange(&self, message: &ControlMessage) -> bool {
        self.lock().code_exchange.advance(message)
    }

    pub(crate) fn take_exchange_seed(&self) -> Option<SasExchangeSeed> {
        let mut state = self.lock();
        if state.binding == Binding::Unbound {
            return None;
        }
        state.code_exchange.take_seed()
    }

    pub(crate) fn release_at_end(&self) {
        let mut state = self.lock();
        state.code_exchange.drop_seed();
        state.registration = None;
    }

    fn key_of(&self, binding: &Binding) -> Option<DuplicateKey> {
        match binding {
            Binding::Unbound => self.establishment_key.clone(),
            Binding::Pairing => None,
            Binding::Transfer(identifier) => Some(DuplicateKey::ControlOfTransfer(identifier.clone())),
        }
    }

    fn lock(&self) -> MutexGuard<'_, BindingState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use wdt_crypto::DeviceFingerprint;
    use wdt_protocol::{ControlMessage, UuidIdentifier};

    use super::{Binding, PairingResultDirection, SessionBinding};
    use crate::test_support::finished_noise_sessions;
    use crate::{DuplicateKey, SessionDisplacement, SessionRegistry};

    const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    fn offer() -> ControlMessage {
        let text = format!(
            r#"{{"type":"transferOffer","transferIdentifier":"{TRANSFER}","title":"t","itemCount":1,"items":[{{"itemIndex":0,"displayName":"a.txt","itemKind":"file","sizeBytes":1}}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}}"#
        );
        ControlMessage::decode(text.as_bytes()).unwrap()
    }

    #[test]
    fn an_offer_binds_the_session_to_its_transfer_once() {
        let binding = SessionBinding::new(Some(DuplicateKey::UnboundControl), None);

        binding.bind_if_unbound(&offer()).unwrap();
        binding
            .bind_if_unbound(&ControlMessage::decode(br#"{"type":"pairingRequest"}"#).unwrap())
            .unwrap();

        assert_eq!(
            binding.current(),
            Binding::Transfer(UuidIdentifier::new(TRANSFER.to_owned()).unwrap())
        );
    }

    #[test]
    fn a_binding_that_loses_the_duplicate_rule_keeps_the_session_unbound() {
        let registry = Arc::new(SessionRegistry::default());
        let (first, second) = (
            DeviceFingerprint::of_public_key(&[1; 32]),
            DeviceFingerprint::of_public_key(&[2; 32]),
        );
        let transfer = DuplicateKey::ControlOfTransfer(UuidIdentifier::new(TRANSFER.to_owned()).unwrap());
        let (smaller, larger) = if first.as_bytes() < second.as_bytes() {
            (first, second)
        } else {
            (second, first)
        };
        let (_held, _held_signal) = registry.register(larger, smaller, Some(transfer)).unwrap();
        let (registration, _signal) = registry.register(larger, larger, None).unwrap();
        let binding = SessionBinding::new(Some(DuplicateKey::UnboundControl), Some(registration));

        assert_eq!(
            binding.bind_if_unbound(&offer()),
            Err(SessionDisplacement::DuplicateSession)
        );
        assert_eq!(binding.current(), Binding::Unbound);
    }

    #[test]
    fn the_end_of_the_session_drops_the_exchange() {
        for has_ended in [false, true] {
            let binding = SessionBinding::new(None, None);
            let (initiator, responder) = finished_noise_sessions();
            for session in [initiator, responder] {
                binding.hold_exchange_seed(session.sas_exchange_seed());
                binding
                    .bind_if_unbound(&ControlMessage::decode(br#"{"type":"pairingRequest"}"#).unwrap())
                    .unwrap();
                binding.note_message(&ControlMessage::decode(br#"{"type":"pairingRequest"}"#).unwrap());
                if has_ended {
                    binding.release_at_end();
                }

                assert_eq!(binding.take_exchange_seed().is_some(), !has_ended);
            }
        }
    }

    #[test]
    fn the_pairing_exchange_is_complete_once_both_results_are_recorded() {
        let binding = SessionBinding::new(None, None);

        assert!(!binding.record_pairing_result(PairingResultDirection::Sent));
        assert!(binding.record_pairing_result(PairingResultDirection::Received));
    }
}
