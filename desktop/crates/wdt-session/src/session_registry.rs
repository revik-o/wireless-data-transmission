use std::collections::HashMap;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use tokio::sync::watch;
use wdt_crypto::DeviceFingerprint;
use wdt_protocol::ErrorCode;

use crate::{DuplicateKey, DuplicateOutcome, DuplicateSessionRule, SessionDisplacement};

const CONCURRENT_SESSIONS_PER_PEER: usize = 8;

struct RegisteredSession {
    registration_number: u64,
    initiator: DeviceFingerprint,
    duplicate_key: Option<DuplicateKey>,
    displacement: Option<watch::Sender<Option<SessionDisplacement>>>,
}

#[derive(Default)]
struct RegistryState {
    next_registration_number: u64,
    sessions: HashMap<DeviceFingerprint, Vec<RegisteredSession>>,
    displaced: HashMap<u64, SessionDisplacement>,
}

#[derive(Default)]
pub struct SessionRegistry {
    state: Mutex<RegistryState>,
}

pub(crate) struct SessionRegistration {
    registry: Arc<SessionRegistry>,
    peer: DeviceFingerprint,
    registration_number: u64,
}

#[derive(Clone)]
pub(crate) struct DisplacementSignal {
    receiver: watch::Receiver<Option<SessionDisplacement>>,
}

type Losers = Vec<(u64, SessionDisplacement)>;

impl SessionRegistry {
    pub fn session_count(&self, peer: &DeviceFingerprint) -> usize {
        self.lock().sessions.get(peer).map_or(0, Vec::len)
    }

    pub(crate) fn register(
        self: &Arc<Self>,
        peer: DeviceFingerprint,
        initiator: DeviceFingerprint,
        duplicate_key: Option<DuplicateKey>,
    ) -> Result<(SessionRegistration, DisplacementSignal), ErrorCode> {
        let mut state = self.lock();
        let RegistryState {
            next_registration_number,
            sessions,
            displaced,
        } = &mut *state;
        let registration_number = *next_registration_number;
        let sessions = sessions.entry(peer).or_default();
        let losers = Self::losers(sessions, registration_number, initiator, duplicate_key.as_ref())
            .map_err(|_| ErrorCode::DuplicateSession)?;
        if sessions.len() - losers.len() >= CONCURRENT_SESSIONS_PER_PEER {
            return Err(ErrorCode::LimitExceeded);
        }
        Self::displace(sessions, displaced, &losers);
        let (displacement_sender, receiver) = watch::channel(None);
        sessions.push(RegisteredSession {
            registration_number,
            initiator,
            duplicate_key,
            displacement: Some(displacement_sender),
        });
        *next_registration_number += 1;
        let registration = SessionRegistration {
            registry: Arc::clone(self),
            peer,
            registration_number,
        };
        Ok((registration, DisplacementSignal { receiver }))
    }

    fn losers(
        sessions: &[RegisteredSession],
        candidate_number: u64,
        candidate_initiator: DeviceFingerprint,
        duplicate_key: Option<&DuplicateKey>,
    ) -> Result<Losers, SessionDisplacement> {
        let mut losers = Vec::new();
        let duplicates = sessions.iter().filter(|session| {
            session.registration_number != candidate_number
                && duplicate_key.is_some()
                && session.duplicate_key.as_ref() == duplicate_key
                && (duplicate_key != Some(&DuplicateKey::UnboundControl) || session.initiator == candidate_initiator)
        });
        for other in duplicates {
            let candidate = (candidate_number, candidate_initiator);
            let existing = (other.registration_number, other.initiator);
            let (older, newer) = if existing.0 < candidate.0 {
                (existing, candidate)
            } else {
                (candidate, existing)
            };
            let (loser, displacement) = match DuplicateSessionRule::resolve(&older.1, &newer.1) {
                DuplicateOutcome::CloseOlder => (older.0, SessionDisplacement::Superseded),
                DuplicateOutcome::CloseOlderWithDuplicateSessionError => {
                    (older.0, SessionDisplacement::DuplicateSession)
                }
                DuplicateOutcome::CloseNewerWithDuplicateSessionError => {
                    (newer.0, SessionDisplacement::DuplicateSession)
                }
            };
            if loser == candidate_number {
                return Err(displacement);
            }
            losers.push((loser, displacement));
        }
        Ok(losers)
    }

    fn displace(
        sessions: &mut Vec<RegisteredSession>,
        displaced: &mut HashMap<u64, SessionDisplacement>,
        losers: &[(u64, SessionDisplacement)],
    ) {
        for (loser, displacement) in losers {
            displaced.insert(*loser, *displacement);
            let sender = sessions
                .iter_mut()
                .find(|session| session.registration_number == *loser)
                .and_then(|session| session.displacement.take());
            if let Some(sender) = sender {
                sender.send_replace(Some(*displacement));
            }
        }
        sessions.retain(|session| !losers.iter().any(|(loser, _)| *loser == session.registration_number));
    }

    fn lock(&self) -> MutexGuard<'_, RegistryState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

impl SessionRegistration {
    pub(crate) fn rebind(&self, duplicate_key: Option<DuplicateKey>) -> Result<(), SessionDisplacement> {
        let mut state = self.registry.lock();
        let RegistryState {
            sessions, displaced, ..
        } = &mut *state;
        let own_displacement = displaced
            .get(&self.registration_number)
            .copied()
            .unwrap_or(SessionDisplacement::Superseded);
        let Some(sessions) = sessions.get_mut(&self.peer) else {
            return Err(own_displacement);
        };
        let Some(initiator) = sessions
            .iter()
            .find(|session| session.registration_number == self.registration_number)
            .map(|session| session.initiator)
        else {
            return Err(own_displacement);
        };
        let losers =
            match SessionRegistry::losers(sessions, self.registration_number, initiator, duplicate_key.as_ref()) {
                Ok(losers) => losers,
                Err(displacement) => {
                    SessionRegistry::displace(sessions, displaced, &[(self.registration_number, displacement)]);
                    return Err(displacement);
                }
            };
        SessionRegistry::displace(sessions, displaced, &losers);
        if let Some(own) = sessions
            .iter_mut()
            .find(|session| session.registration_number == self.registration_number)
        {
            own.duplicate_key = duplicate_key;
        }
        Ok(())
    }
}

impl DisplacementSignal {
    pub(crate) fn try_displaced(&self) -> Option<SessionDisplacement> {
        *self.receiver.borrow()
    }

    pub(crate) async fn displaced(&mut self) -> SessionDisplacement {
        let displacement = self
            .receiver
            .wait_for(Option::is_some)
            .await
            .ok()
            .and_then(|displacement| *displacement);
        match displacement {
            Some(displacement) => displacement,
            None => std::future::pending().await,
        }
    }
}

impl Drop for SessionRegistration {
    fn drop(&mut self) {
        let mut state = self.registry.lock();
        state.displaced.remove(&self.registration_number);
        if let Some(sessions) = state.sessions.get_mut(&self.peer) {
            sessions.retain(|session| session.registration_number != self.registration_number);
            if sessions.is_empty() {
                state.sessions.remove(&self.peer);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use wdt_crypto::DeviceFingerprint;
    use wdt_protocol::{ErrorCode, UuidIdentifier};

    use std::time::Duration;

    use tokio::time::timeout;

    use super::{DisplacementSignal, SessionRegistry};
    use crate::{DuplicateKey, SessionDisplacement};

    async fn displacement_of(signal: &mut DisplacementSignal) -> SessionDisplacement {
        timeout(Duration::from_secs(5), signal.displaced())
            .await
            .expect("the session was not displaced")
    }

    fn fingerprint(seed: u8) -> DeviceFingerprint {
        DeviceFingerprint::of_public_key(&[seed; 32])
    }

    fn ordered_pair() -> (DeviceFingerprint, DeviceFingerprint) {
        let (first, second) = (fingerprint(1), fingerprint(2));
        if first.as_bytes() < second.as_bytes() {
            (first, second)
        } else {
            (second, first)
        }
    }

    fn transfer_key() -> DuplicateKey {
        DuplicateKey::ControlOfTransfer(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
    }

    #[tokio::test]
    async fn a_newer_duplicate_of_the_same_initiator_supersedes_the_older_session() {
        let registry = Arc::new(SessionRegistry::default());
        let peer = fingerprint(1);
        let (_older, mut older) = registry.register(peer, peer, Some(DuplicateKey::Presence)).unwrap();

        let _newer = registry.register(peer, peer, Some(DuplicateKey::Presence)).unwrap();

        assert_eq!(displacement_of(&mut older).await, SessionDisplacement::Superseded);
        assert_eq!(registry.session_count(&peer), 1);
    }

    #[tokio::test]
    async fn between_two_initiators_the_session_of_the_smaller_fingerprint_survives() {
        let registry = Arc::new(SessionRegistry::default());
        let (smaller, larger) = ordered_pair();
        let (_from_larger, mut from_larger) = registry.register(larger, larger, Some(DuplicateKey::Presence)).unwrap();

        let _from_smaller = registry
            .register(larger, smaller, Some(DuplicateKey::Presence))
            .unwrap();
        let refused = registry.register(larger, larger, Some(DuplicateKey::Presence));

        assert_eq!(
            displacement_of(&mut from_larger).await,
            SessionDisplacement::DuplicateSession
        );
        assert_eq!(refused.err(), Some(ErrorCode::DuplicateSession));
    }

    #[tokio::test]
    async fn unbound_control_sessions_of_two_initiators_both_stay_and_the_newest_of_one_initiator_wins() {
        let registry = Arc::new(SessionRegistry::default());
        let (smaller, larger) = ordered_pair();
        for (first, second) in [(smaller, larger), (larger, smaller)] {
            let key = Some(DuplicateKey::UnboundControl);
            let (_first, first_signal) = registry.register(larger, first, key.clone()).unwrap();
            let (_second, second_signal) = registry.register(larger, second, key.clone()).unwrap();
            assert_eq!(registry.session_count(&larger), 2);
            assert_eq!(first_signal.try_displaced(), None);
            assert_eq!(second_signal.try_displaced(), None);

            let _replacement = registry.register(larger, first, key).unwrap();

            assert_eq!(first_signal.try_displaced(), Some(SessionDisplacement::Superseded));
            assert_eq!(second_signal.try_displaced(), None);
            assert_eq!(registry.session_count(&larger), 2);
        }
    }

    #[tokio::test]
    async fn binding_a_second_control_session_to_the_same_transfer_applies_the_rule_again() {
        let registry = Arc::new(SessionRegistry::default());
        let peer = fingerprint(1);
        let (first, mut first_signal) = registry.register(peer, peer, None).unwrap();
        let (second, _second_signal) = registry.register(peer, peer, None).unwrap();
        first.rebind(Some(transfer_key())).unwrap();

        second.rebind(Some(transfer_key())).unwrap();

        assert_eq!(
            displacement_of(&mut first_signal).await,
            SessionDisplacement::Superseded
        );
        assert_eq!(registry.session_count(&peer), 1);
    }

    #[tokio::test]
    async fn a_session_that_loses_its_rebind_is_signalled_and_leaves_the_registry() {
        let registry = Arc::new(SessionRegistry::default());
        let (smaller, larger) = ordered_pair();
        let (_from_smaller, _smaller_signal) = registry.register(larger, smaller, Some(transfer_key())).unwrap();
        let (from_larger, mut larger_signal) = registry.register(larger, larger, None).unwrap();

        assert_eq!(
            from_larger.rebind(Some(transfer_key())),
            Err(SessionDisplacement::DuplicateSession)
        );
        assert_eq!(
            displacement_of(&mut larger_signal).await,
            SessionDisplacement::DuplicateSession
        );
        assert_eq!(registry.session_count(&larger), 1);
    }

    #[test]
    fn a_rebind_after_the_registration_was_displaced_reports_that_displacement() {
        let registry = Arc::new(SessionRegistry::default());
        let (smaller, larger) = ordered_pair();
        let (from_larger, _larger_signal) = registry.register(larger, larger, Some(DuplicateKey::Presence)).unwrap();
        let (_from_smaller, _smaller_signal) = registry
            .register(larger, smaller, Some(DuplicateKey::Presence))
            .unwrap();

        assert_eq!(
            from_larger.rebind(Some(transfer_key())),
            Err(SessionDisplacement::DuplicateSession)
        );
        drop(from_larger);
        assert!(registry.lock().displaced.is_empty());
    }

    #[test]
    fn the_ninth_session_of_a_peer_is_refused_and_duplicates_do_not_fill_the_limit() {
        let registry = Arc::new(SessionRegistry::default());
        let peer = fingerprint(1);
        let held: Vec<_> = (0..8).map(|_| registry.register(peer, peer, None).unwrap()).collect();

        assert_eq!(
            registry.register(peer, peer, None).err(),
            Some(ErrorCode::LimitExceeded)
        );
        drop(held);
        let _presence = registry.register(peer, peer, Some(DuplicateKey::Presence)).unwrap();
        let _replacements: Vec<_> = (0..20)
            .map(|_| registry.register(peer, peer, Some(DuplicateKey::Presence)).unwrap())
            .collect();
        assert_eq!(registry.session_count(&peer), 1);
    }
}
