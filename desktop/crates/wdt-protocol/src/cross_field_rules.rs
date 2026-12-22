use crate::ProtocolError;

pub trait CrossFieldRules {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError>;
}
