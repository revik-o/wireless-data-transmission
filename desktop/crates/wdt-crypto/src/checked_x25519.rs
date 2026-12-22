use std::sync::Arc;

use snow::Error;
use snow::types::{Dh, Random};

use crate::diffie_hellman_audit::DiffieHellmanAudit;
use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::public_key_check::PublicKeyCheck;

pub struct CheckedX25519 {
    inner: Box<dyn Dh>,
    audit: Arc<DiffieHellmanAudit>,
}

impl CheckedX25519 {
    pub fn wrapping(inner: Box<dyn Dh>, audit: Arc<DiffieHellmanAudit>) -> Self {
        Self { inner, audit }
    }
}

impl Drop for CheckedX25519 {
    fn drop(&mut self) {
        self.inner.set(&[0; KEY_LENGTH]);
    }
}

impl Dh for CheckedX25519 {
    fn name(&self) -> &'static str {
        self.inner.name()
    }

    fn pub_len(&self) -> usize {
        self.inner.pub_len()
    }

    fn priv_len(&self) -> usize {
        self.inner.priv_len()
    }

    fn set(&mut self, private_key: &[u8]) {
        self.inner.set(private_key);
    }

    fn generate(&mut self, random_source: &mut dyn Random) -> Result<(), Error> {
        self.inner.generate(random_source)
    }

    fn pubkey(&self) -> &[u8] {
        self.inner.pubkey()
    }

    fn privkey(&self) -> &[u8] {
        self.inner.privkey()
    }

    fn dh(&self, public_key: &[u8], shared_secret: &mut [u8]) -> Result<(), Error> {
        #[cfg(test)]
        self.audit.start_operation();
        let remote_key = public_key.get(..self.inner.pub_len()).ok_or(Error::Dh)?;
        PublicKeyCheck::ensure_canonical(remote_key).map_err(|kind| {
            self.audit.record_failure(kind);
            Error::Dh
        })?;
        self.inner.dh(remote_key, shared_secret)?;
        PublicKeyCheck::ensure_not_all_zero(shared_secret.get(..self.inner.dh_len()).ok_or(Error::Dh)?).map_err(
            |kind| {
                self.audit.record_failure(kind);
                Error::Dh
            },
        )
    }
}
