use crate::CryptoError;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HostileKeyKind {
    NonCanonical,
    LowOrder,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct HostileKeyFailure {
    pub kind: HostileKeyKind,
    #[cfg(test)]
    pub operation_number: u8,
}

impl From<HostileKeyKind> for CryptoError {
    fn from(kind: HostileKeyKind) -> Self {
        match kind {
            HostileKeyKind::NonCanonical => Self::NonCanonicalKey,
            HostileKeyKind::LowOrder => Self::LowOrderKey,
        }
    }
}
