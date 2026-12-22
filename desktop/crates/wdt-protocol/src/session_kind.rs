#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionKind {
    TransferStream,
    Presence,
    WithoutTransfer,
}
