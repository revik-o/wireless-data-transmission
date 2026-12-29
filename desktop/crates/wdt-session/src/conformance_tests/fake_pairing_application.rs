use std::sync::Arc;

use futures::StreamExt;
use tokio::sync::{Notify, mpsc, watch};
use tokio::task::JoinHandle;
use tokio::time::timeout;
use wdt_crypto::{DeviceFingerprint, SasCode, SasExchangeStart, SasNonceValue, SasResponder};
use wdt_protocol::{
    ControlMessage, PairingFailureReason, PairingResult, PairingToken, SasCommitment, SasReveal, SasValue,
};

use super::scripted_peer::EVENT_LIMIT;
use crate::test_support::FakeTrustView;
use crate::{LocalTrustView, PeerStanding, SessionConnection, SessionInbound};

const DELIVERY_CAPACITY: usize = 64;

pub struct FakePairingApplication {
    delivered: mpsc::Receiver<SessionInbound>,
    shown_code: watch::Receiver<Option<SasCode>>,
    task: JoinHandle<()>,
    cancellation: Arc<Notify>,
}

impl FakePairingApplication {
    pub fn start(mut connection: SessionConnection, trust_view: Arc<FakeTrustView>) -> Self {
        let mut inbound = connection.subscribe().unwrap();
        let (sender, delivered) = mpsc::channel(DELIVERY_CAPACITY);
        let (code_sender, shown_code) = watch::channel(None);
        let cancellation = Arc::new(Notify::new());
        let cancelled = cancellation.clone();
        let task = tokio::spawn(async move {
            let mut responder_exchange = None;
            let mut has_cancelled = false;
            loop {
                let item = tokio::select! {
                    () = cancelled.notified() => {
                        has_cancelled = true;
                        let result = PairingResult {
                            trusted: false,
                            failure_reason: Some(PairingFailureReason::Cancelled),
                        };
                        let _ = connection.send_message(&ControlMessage::PairingResult(result)).await;
                        continue;
                    }
                    item = inbound.next() => item,
                };
                let Some(item) = item else {
                    break;
                };
                match &item {
                    SessionInbound::Message(ControlMessage::PairingRequest(request)) => match &request.pairing_token {
                        Some(token) => {
                            let result = Self::answer(&trust_view, connection.remote_fingerprint, token);
                            let _ = connection.send_message(&ControlMessage::PairingResult(result)).await;
                        }
                        None => responder_exchange = Some(Self::commit(&connection).await),
                    },
                    SessionInbound::Message(ControlMessage::TransferOffer(_))
                        if trust_view.standing_of(&connection.remote_fingerprint) == PeerStanding::Unknown =>
                    {
                        responder_exchange = Some(Self::commit(&connection).await);
                    }
                    SessionInbound::Message(ControlMessage::SasNonce(body)) => {
                        if let Some(exchange) = responder_exchange.take() {
                            code_sender
                                .send_replace(Some(Self::reveal(&connection, exchange, &body.initiator_nonce).await));
                        }
                    }
                    SessionInbound::Message(ControlMessage::PairingResult(result))
                        if !result.trusted && !has_cancelled =>
                    {
                        let _ = connection
                            .send_message(&ControlMessage::PairingResult(result.clone()))
                            .await;
                    }
                    _ => {}
                }
                let _ = sender.send(item).await;
            }
        });
        Self {
            delivered,
            shown_code,
            task,
            cancellation,
        }
    }

    pub fn cancel_pairing(&self) {
        self.cancellation.notify_one();
    }

    pub fn shown_code(&self) -> watch::Receiver<Option<SasCode>> {
        self.shown_code.clone()
    }

    async fn commit(connection: &SessionConnection) -> SasResponder {
        let Ok(SasExchangeStart::Responder { exchange, commitment }) = connection.start_sas_exchange() else {
            panic!("the device under test is not the responder");
        };
        let commitment = SasValue::from_bytes(*commitment.as_bytes());
        let message = ControlMessage::SasCommitment(SasCommitment { commitment });
        let _ = connection.send_message(&message).await;
        exchange
    }

    async fn reveal(connection: &SessionConnection, exchange: SasResponder, initiator_nonce: &SasValue) -> SasCode {
        let opening = exchange
            .reveal(&SasNonceValue::from_bytes(*initiator_nonce.as_bytes()))
            .unwrap();
        let responder_nonce = SasValue::from_bytes(*opening.responder_nonce.as_bytes());
        let message = ControlMessage::SasReveal(SasReveal { responder_nonce });
        let _ = connection.send_message(&message).await;
        opening.code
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
