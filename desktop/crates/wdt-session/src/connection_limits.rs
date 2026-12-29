use std::collections::{HashMap, HashSet, VecDeque};
use std::net::Ipv4Addr;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use tokio::sync::watch;
use tokio::time::Instant;
use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{PairingToken, ProtocolLimits};

const CONNECTION_WINDOW: Duration = Duration::from_secs(10);
const RECENT_ADDRESSES_CAPACITY: usize = 1024;
const CONNECTIONS_PER_ADDRESS_IN_WINDOW: usize = 10;
const PENDING_HANDSHAKES_PER_ADDRESS: usize = 4;
const PENDING_HANDSHAKES_IN_TOTAL: usize = 16;
const UNKNOWN_SESSIONS_IN_TOTAL: usize = 4;
const REQUEST_WINDOW: Duration = Duration::from_secs(60);
const REQUESTS_PER_FINGERPRINT_IN_WINDOW: usize = 3;
const UNKNOWN_REQUESTS_IN_TOTAL_IN_WINDOW: usize = 10;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct LimitExceeded;

struct RecentRequest {
    requested_at: Instant,
    fingerprint: DeviceFingerprint,
    is_of_a_stranger: bool,
}

#[derive(Default)]
struct LimitState {
    recent_connections: HashMap<Ipv4Addr, VecDeque<Instant>>,
    pending_handshakes: HashMap<Ipv4Addr, usize>,
    unknown_sessions: HashSet<DeviceFingerprint>,
    token_sessions: HashSet<PairingToken>,
    recent_requests: VecDeque<RecentRequest>,
    closing_strangers: VecDeque<(u64, watch::Sender<bool>)>,
    closing_places_taken: u64,
}

#[derive(Default)]
pub struct ConnectionLimits {
    state: Mutex<LimitState>,
}

pub(crate) struct PendingHandshakePermit {
    limits: Arc<ConnectionLimits>,
    address: Ipv4Addr,
}

pub(crate) struct ClosingPlace {
    limits: Arc<ConnectionLimits>,
    number: u64,
}

pub(crate) enum AdmissionPermit {
    UnknownSession {
        limits: Arc<ConnectionLimits>,
        fingerprint: DeviceFingerprint,
    },
    TokenSession {
        limits: Arc<ConnectionLimits>,
        token: PairingToken,
    },
}

impl ConnectionLimits {
    pub(crate) fn admit_connection(
        self: &Arc<Self>,
        address: Ipv4Addr,
    ) -> Result<PendingHandshakePermit, LimitExceeded> {
        let now = Instant::now();
        let mut state = self.lock();
        state.recent_connections.retain(|_, accepted_times| {
            accepted_times.retain(|accepted_at| now.saturating_duration_since(*accepted_at) < CONNECTION_WINDOW);
            !accepted_times.is_empty()
        });
        let recent_for_address = state.recent_connections.get(&address).map_or(0, VecDeque::len);
        let pending_for_address = state.pending_handshakes.get(&address).copied().unwrap_or(0);
        let pending_in_total: usize = state.pending_handshakes.values().sum();
        if recent_for_address >= CONNECTIONS_PER_ADDRESS_IN_WINDOW
            || pending_for_address >= PENDING_HANDSHAKES_PER_ADDRESS
            || pending_in_total >= PENDING_HANDSHAKES_IN_TOTAL
        {
            return Err(LimitExceeded);
        }
        if !state.recent_connections.contains_key(&address)
            && state.recent_connections.len() >= RECENT_ADDRESSES_CAPACITY
        {
            let oldest = state
                .recent_connections
                .iter()
                .min_by_key(|(_, accepted_times)| accepted_times.back().copied())
                .map(|(oldest_address, _)| *oldest_address);
            if let Some(oldest_address) = oldest {
                state.recent_connections.remove(&oldest_address);
            }
        }
        state.recent_connections.entry(address).or_default().push_back(now);
        *state.pending_handshakes.entry(address).or_default() += 1;
        Ok(PendingHandshakePermit {
            limits: Arc::clone(self),
            address,
        })
    }

    pub(crate) fn acquire_unknown_session(
        self: &Arc<Self>,
        fingerprint: DeviceFingerprint,
    ) -> Result<AdmissionPermit, LimitExceeded> {
        let mut state = self.lock();
        if state.unknown_sessions.len() >= UNKNOWN_SESSIONS_IN_TOTAL || !state.unknown_sessions.insert(fingerprint) {
            return Err(LimitExceeded);
        }
        Ok(AdmissionPermit::UnknownSession {
            limits: Arc::clone(self),
            fingerprint,
        })
    }

    pub(crate) fn acquire_token_session(
        self: &Arc<Self>,
        token: PairingToken,
    ) -> Result<AdmissionPermit, LimitExceeded> {
        if !self.lock().token_sessions.insert(token.clone()) {
            return Err(LimitExceeded);
        }
        Ok(AdmissionPermit::TokenSession {
            limits: Arc::clone(self),
            token,
        })
    }

    pub(crate) fn take_closing_place(self: &Arc<Self>, eviction: watch::Sender<bool>) -> ClosingPlace {
        let (number, evicted) = {
            let mut state = self.lock();
            state.closing_places_taken += 1;
            let number = state.closing_places_taken;
            state.closing_strangers.push_back((number, eviction));
            let is_over =
                state.closing_strangers.len() > ProtocolLimits::MAXIMUM_CLOSING_CONNECTIONS_OF_UNKNOWN_DEVICES;
            (number, is_over.then(|| state.closing_strangers.pop_front()).flatten())
        };
        if let Some((_, eviction)) = evicted {
            eviction.send_replace(true);
        }
        ClosingPlace {
            limits: Arc::clone(self),
            number,
        }
    }

    #[cfg(test)]
    pub(crate) fn closing_stranger_count(&self) -> usize {
        self.lock().closing_strangers.len()
    }

    #[cfg(test)]
    pub(crate) fn pending_handshake_count(&self) -> usize {
        self.lock().pending_handshakes.values().sum()
    }

    pub fn token_session_count(&self) -> usize {
        self.lock().token_sessions.len()
    }

    pub fn unknown_session_count(&self) -> usize {
        self.lock().unknown_sessions.len()
    }

    pub(crate) fn admit_request(
        &self,
        fingerprint: DeviceFingerprint,
        is_of_a_stranger: bool,
    ) -> Result<(), LimitExceeded> {
        let now = Instant::now();
        let mut state = self.lock();
        state
            .recent_requests
            .retain(|request| now.saturating_duration_since(request.requested_at) < REQUEST_WINDOW);
        let requests_of_fingerprint = state
            .recent_requests
            .iter()
            .filter(|request| request.fingerprint == fingerprint)
            .count();
        let requests_of_strangers = state
            .recent_requests
            .iter()
            .filter(|request| request.is_of_a_stranger)
            .count();
        let is_over_the_total = is_of_a_stranger && requests_of_strangers >= UNKNOWN_REQUESTS_IN_TOTAL_IN_WINDOW;
        if requests_of_fingerprint >= REQUESTS_PER_FINGERPRINT_IN_WINDOW || is_over_the_total {
            return Err(LimitExceeded);
        }
        state.recent_requests.push_back(RecentRequest {
            requested_at: now,
            fingerprint,
            is_of_a_stranger,
        });
        Ok(())
    }

    fn lock(&self) -> MutexGuard<'_, LimitState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

impl Drop for PendingHandshakePermit {
    fn drop(&mut self) {
        let mut state = self.limits.lock();
        if let Some(pending) = state.pending_handshakes.get_mut(&self.address) {
            *pending -= 1;
            if *pending == 0 {
                state.pending_handshakes.remove(&self.address);
            }
        }
    }
}

impl Drop for ClosingPlace {
    fn drop(&mut self) {
        self.limits
            .lock()
            .closing_strangers
            .retain(|(number, _)| *number != self.number);
    }
}

impl Drop for AdmissionPermit {
    fn drop(&mut self) {
        match self {
            Self::UnknownSession { limits, fingerprint } => {
                limits.lock().unknown_sessions.remove(fingerprint);
            }
            Self::TokenSession { limits, token } => {
                limits.lock().token_sessions.remove(token);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;
    use std::sync::Arc;
    use std::time::Duration;

    use tokio::time::advance;
    use wdt_crypto::DeviceFingerprint;

    use super::{ConnectionLimits, LimitExceeded};

    fn address(last_octet: u8) -> Ipv4Addr {
        Ipv4Addr::new(192, 168, 1, last_octet)
    }

    fn fingerprint(seed: u8) -> DeviceFingerprint {
        DeviceFingerprint::of_public_key(&[seed; 32])
    }

    #[tokio::test(start_paused = true)]
    async fn closes_the_eleventh_connection_of_one_address_in_ten_seconds_and_admits_another_after_the_window() {
        let limits = Arc::new(ConnectionLimits::default());
        for _ in 0..10 {
            assert!(limits.admit_connection(address(7)).is_ok());
        }
        assert_eq!(limits.admit_connection(address(7)).map(drop), Err(LimitExceeded));
        assert!(limits.admit_connection(address(8)).is_ok());

        advance(Duration::from_millis(9_999)).await;
        assert!(limits.admit_connection(address(7)).is_err());
        advance(Duration::from_millis(10_001)).await;
        assert!(limits.admit_connection(address(7)).is_ok());
    }

    #[tokio::test(start_paused = true)]
    async fn refused_attempts_do_not_extend_the_window_and_expired_entries_are_removed() {
        let limits = Arc::new(ConnectionLimits::default());
        for _ in 0..10 {
            assert!(limits.admit_connection(address(7)).is_ok());
        }
        advance(Duration::from_secs(6)).await;
        for _ in 0..50 {
            assert!(limits.admit_connection(address(7)).is_err());
        }
        advance(Duration::from_secs(5)).await;
        assert!(limits.admit_connection(address(7)).is_ok());

        advance(Duration::from_secs(11)).await;
        assert!(limits.admit_connection(address(9)).is_ok());
        assert_eq!(limits.lock().recent_connections.len(), 1);
    }

    #[tokio::test(start_paused = true)]
    async fn remembers_at_most_1024_addresses_and_evicts_the_one_seen_longest_ago() {
        let limits = Arc::new(ConnectionLimits::default());
        for index in 0..1100_u32 {
            assert!(limits.admit_connection(Ipv4Addr::from(0x0a00_0000 + index)).is_ok());
            advance(Duration::from_millis(1)).await;
        }

        let state = limits.lock();
        assert_eq!(state.recent_connections.len(), 1024);
        assert!(!state.recent_connections.contains_key(&Ipv4Addr::from(0x0a00_0000)));
        assert!(
            state
                .recent_connections
                .contains_key(&Ipv4Addr::from(0x0a00_0000 + 1099))
        );
    }

    #[tokio::test(start_paused = true)]
    async fn allows_four_pending_handshakes_per_address_and_sixteen_in_total() {
        let limits = Arc::new(ConnectionLimits::default());
        let mut permits = Vec::new();
        for _ in 0..4 {
            permits.push(limits.admit_connection(address(1)).unwrap());
        }
        assert_eq!(limits.admit_connection(address(1)).map(drop), Err(LimitExceeded));
        for last_octet in 2..=4 {
            for _ in 0..4 {
                permits.push(limits.admit_connection(address(last_octet)).unwrap());
            }
        }
        assert_eq!(limits.admit_connection(address(5)).map(drop), Err(LimitExceeded));

        permits.truncate(15);
        assert!(limits.admit_connection(address(5)).is_ok());
    }

    #[test]
    fn allows_one_unknown_session_per_fingerprint_and_four_in_total() {
        let limits = Arc::new(ConnectionLimits::default());
        let first = limits.acquire_unknown_session(fingerprint(1)).unwrap();
        assert!(limits.acquire_unknown_session(fingerprint(1)).is_err());
        let _others: Vec<_> = (2..=4)
            .map(|seed| limits.acquire_unknown_session(fingerprint(seed)).unwrap())
            .collect();
        assert!(limits.acquire_unknown_session(fingerprint(5)).is_err());

        drop(first);
        assert!(limits.acquire_unknown_session(fingerprint(1)).is_ok());
    }

    #[test]
    fn holds_one_token_session_per_token_and_frees_the_slot_when_the_session_ends() {
        let limits = Arc::new(ConnectionLimits::default());
        let token = wdt_protocol::PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPEE".to_owned()).unwrap();
        let first = limits.acquire_token_session(token.clone()).unwrap();

        assert!(limits.acquire_token_session(token.clone()).is_err());
        assert_eq!(limits.token_session_count(), 1);
        drop(first);
        assert!(limits.acquire_token_session(token).is_ok());
    }

    #[tokio::test(start_paused = true)]
    async fn limits_the_requests_of_strangers_to_three_per_fingerprint_and_ten_in_total_per_minute() {
        let limits = ConnectionLimits::default();
        for _ in 0..3 {
            assert!(limits.admit_request(fingerprint(1), true).is_ok());
        }
        assert!(limits.admit_request(fingerprint(1), true).is_err());
        for seed in [2, 2, 2, 3, 3, 3, 4] {
            assert!(limits.admit_request(fingerprint(seed), true).is_ok());
        }
        assert!(limits.admit_request(fingerprint(5), true).is_err());

        advance(Duration::from_millis(59_999)).await;
        assert!(limits.admit_request(fingerprint(5), true).is_err());
        advance(Duration::from_millis(1)).await;
        assert!(limits.admit_request(fingerprint(5), true).is_ok());
    }

    #[test]
    fn a_trusted_device_has_three_requests_of_its_own_outside_the_total_of_the_strangers() {
        let limits = ConnectionLimits::default();
        for _ in 0..3 {
            assert!(limits.admit_request(fingerprint(9), false).is_ok());
        }
        assert!(limits.admit_request(fingerprint(9), false).is_err());

        for seed in [1, 1, 1, 2, 2, 2, 3, 3, 3, 4] {
            assert!(limits.admit_request(fingerprint(seed), true).is_ok());
        }

        assert!(limits.admit_request(fingerprint(5), true).is_err());
        assert!(limits.admit_request(fingerprint(8), false).is_ok());
    }
}
