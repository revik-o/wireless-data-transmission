mod hostile_key_vectors;
mod noise_handshake_vectors;
mod official_noise_vectors;
mod sas_commitment_check_vectors;
mod sas_vectors;
mod snow_nonce_comparison;
mod transport_nonce_vectors;
mod vector_loader;

use std::sync::Arc;

use snow::HandshakeState;

use crate::diffie_hellman_audit::DiffieHellmanAudit;
use crate::{NoiseHandshake, NoiseRole, StaticKeyPair};

#[allow(clippy::disallowed_methods)]
fn raw_snow_state_with_fixed_ephemeral(
    role: NoiseRole,
    static_key_pair: &StaticKeyPair,
    prologue: &[u8],
    ephemeral_private_key: &[u8],
) -> HandshakeState {
    let audit = Arc::new(DiffieHellmanAudit::default());
    let builder = NoiseHandshake::configured_builder(&audit, static_key_pair, prologue)
        .unwrap()
        .fixed_ephemeral_key_for_testing_only(ephemeral_private_key);
    match role {
        NoiseRole::Initiator => builder.build_initiator().unwrap(),
        NoiseRole::Responder => builder.build_responder().unwrap(),
    }
}
