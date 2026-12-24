use tokio::sync::broadcast;
use wdt_crypto::{DeviceFingerprint, NoiseRole, SasCode, TransportCipher};
use wdt_protocol::{DeviceHello, PairingToken};

use crate::{AdmissionPermit, ConnectionIntent, PeerStanding, SessionScope, TrustRevocation};

#[derive(bon::Builder)]
pub struct EstablishedHandshake {
    pub role: NoiseRole,
    pub local_fingerprint: DeviceFingerprint,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
    pub sas_code: SasCode,
    pub send_cipher: TransportCipher,
    pub receive_cipher: TransportCipher,
    pub scope: SessionScope,
    pub admitted_standing: PeerStanding,
    pub admission_permit: Option<AdmissionPermit>,
    pub admitted_pairing_token: Option<PairingToken>,
    pub identity_generation: u64,
    pub revocation_count: u64,
    pub revocations: broadcast::Receiver<TrustRevocation>,
}
