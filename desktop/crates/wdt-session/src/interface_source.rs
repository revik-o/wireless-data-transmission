use tokio::sync::watch;

use crate::NetworkInterface;

pub trait InterfaceSource: Send + Sync {
    fn subscribe(&self) -> watch::Receiver<Vec<NetworkInterface>>;
}
