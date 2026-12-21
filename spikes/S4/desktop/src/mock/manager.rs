use std::collections::HashMap;
use std::sync::Arc;

use tokio::sync::Mutex;
use zbus::interface;
use zbus::object_server::SignalEmitter;
use zbus::{ObjectPath, OwnedObjectPath, OwnedVariant, Variant};

pub(crate) struct MockManager {
    pub(crate) modems: Arc<Mutex<Vec<OwnedObjectPath>>>,
}

#[interface(name = "org.ofono.Manager")]
impl MockManager {
    async fn get_modems(&self) -> HashMap<OwnedObjectPath, HashMap<String, OwnedVariant>> {
        self.modems
            .lock()
            .await
            .iter()
            .map(|path| (path.clone(), HashMap::new()))
            .collect()
    }

    #[zbus(signal)]
    pub(crate) async fn modem_added(
        emitter: &SignalEmitter<'_>,
        path: ObjectPath<'_>,
        properties: HashMap<&str, Variant<'_>>,
    ) -> zbus::Result<()>;

    #[zbus(signal)]
    pub(crate) async fn modem_removed(
        emitter: &SignalEmitter<'_>,
        path: ObjectPath<'_>,
    ) -> zbus::Result<()>;
}
