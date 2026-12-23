use std::net::Ipv4Addr;

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct NetworkInterface {
    pub name: String,
    pub address: Ipv4Addr,
    pub prefix_length: u8,
    pub is_up: bool,
}
