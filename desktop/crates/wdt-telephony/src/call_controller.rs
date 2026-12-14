use crate::TelephonyError;

pub trait CallController: Send {
    fn reject_incoming_call(&self) -> Result<(), TelephonyError>;
}
