use std::sync::Arc;

use futures::StreamExt;
use tokio::sync::mpsc;
use tokio::task::JoinHandle;
use tokio::time::timeout;
use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{ControlMessage, PairingFailureReason, PairingResult, PairingToken};

use super::scripted_peer::EVENT_LIMIT;
use crate::test_support::FakeTrustView;
use crate::{LocalTrustView, PeerStanding, SessionConnection, SessionInbound};

const DELIVERY_CAPACITY: usize = 64;

pub struct FakePairingApplication {
    delivered: mpsc::Receiver<SessionInbound>,
    task: JoinHandle<()>,
}

impl FakePairingApplication {
    pub fn start(mut connection: SessionConnection, trust_view: Arc<FakeTrustView>) -> Self {
        let mut inbound = connection.subscribe().unwrap();
        let (sender, delivered) = mpsc::channel(DELIVERY_CAPACITY);
        let task = tokio::spawn(async move {
            while let Some(item) = inbound.next().await {
                if let SessionInbound::Message(ControlMessage::PairingRequest(request)) = &item
                    && let Some(token) = &request.pairing_token
                {
                    let result = Self::answer(&trust_view, connection.remote_fingerprint, token);
                    let _ = connection.send_message(&ControlMessage::PairingResult(result)).await;
                }
                let _ = sender.send(item).await;
            }
        });
        Self { delivered, task }
    }

    pub async fn next_delivered(&mut self) -> Option<SessionInbound> {
        timeout(EVENT_LIMIT, self.delivered.recv())
            .await
            .expect("nothing was delivered")
    }

    fn answer(
        trust_view: &FakeTrustView,
        remote_fingerprint: DeviceFingerprint,
        token: &PairingToken,
    ) -> PairingResult {
        if trust_view.valid_pairing_token().as_ref() != Some(token) {
            return PairingResult {
                trusted: false,
                failure_reason: Some(PairingFailureReason::PairingRejected),
            };
        }
        trust_view.consume_token();
        trust_view.set_standing(remote_fingerprint, PeerStanding::TrustedByPairing);
        PairingResult {
            trusted: true,
            failure_reason: None,
        }
    }
}

impl Drop for FakePairingApplication {
    fn drop(&mut self) {
        self.task.abort();
    }
}
