use wdt_crypto::{DeviceFingerprint, NoiseRole, SasCode, TransportCipher};
use wdt_protocol::DeviceHello;

use crate::{ConnectionIntent, PeerStanding, SessionScope, UnknownSessionPermit};

#[derive(bon::Builder)]
pub struct EstablishedHandshake {
    pub role: NoiseRole,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
    pub sas_code: SasCode,
    pub send_cipher: TransportCipher,
    pub receive_cipher: TransportCipher,
    pub scope: SessionScope,
    pub admitted_standing: PeerStanding,
    pub unknown_session_permit: Option<UnknownSessionPermit>,
}
