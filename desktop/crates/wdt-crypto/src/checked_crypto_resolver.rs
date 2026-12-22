use std::sync::Arc;

use snow::params::{CipherChoice, DHChoice, HashChoice};
use snow::resolvers::{CryptoResolver, DefaultResolver};
use snow::types::{Cipher, Dh, Hash, Random};

use crate::checked_x25519::CheckedX25519;
use crate::diffie_hellman_audit::DiffieHellmanAudit;
use crate::wiping_cipher::WipingCipher;

pub struct CheckedCryptoResolver {
    default_resolver: DefaultResolver,
    audit: Arc<DiffieHellmanAudit>,
}

impl CheckedCryptoResolver {
    pub fn reporting_to(audit: Arc<DiffieHellmanAudit>) -> Self {
        Self {
            default_resolver: DefaultResolver,
            audit,
        }
    }
}

impl CryptoResolver for CheckedCryptoResolver {
    fn resolve_rng(&self) -> Option<Box<dyn Random>> {
        self.default_resolver.resolve_rng()
    }

    fn resolve_dh(&self, choice: &DHChoice) -> Option<Box<dyn Dh>> {
        let inner = self.default_resolver.resolve_dh(choice)?;
        if matches!(choice, DHChoice::Curve25519) {
            return Some(Box::new(CheckedX25519::wrapping(inner, Arc::clone(&self.audit))));
        }
        Some(inner)
    }

    fn resolve_hash(&self, choice: &HashChoice) -> Option<Box<dyn Hash>> {
        self.default_resolver.resolve_hash(choice)
    }

    fn resolve_cipher(&self, choice: &CipherChoice) -> Option<Box<dyn Cipher>> {
        self.default_resolver
            .resolve_cipher(choice)
            .map(|cipher| Box::new(WipingCipher::wrapping(cipher)) as Box<dyn Cipher>)
    }
}
