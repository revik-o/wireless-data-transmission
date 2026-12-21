use std::collections::HashMap;
use std::sync::Arc;

use tokio::sync::Mutex;
use zbus::OwnedObjectPath;
use zbus::object_server::SignalEmitter;
use zbus::{Connection, fdo};

use super::audio_gateway::MockAudioGateway;
use super::call::MockCall;
use super::error_style::InvalidStateErrorStyle;
use super::manager::MockManager;
use crate::call_state::CallState;
use crate::names::{MANAGER_PATH, SERVICE_NAME};

#[derive(bon::Builder)]
pub struct MockTelephonyService {
    connection: Connection,
    modems: Arc<Mutex<Vec<OwnedObjectPath>>>,
    invalid_state_error_style: InvalidStateErrorStyle,
}

impl MockTelephonyService {
    pub async fn start(
        bus_address: &str,
        invalid_state_error_style: InvalidStateErrorStyle,
    ) -> zbus::Result<Self> {
        let modems = Arc::new(Mutex::new(Vec::new()));
        let connection = zbus::connection::Builder::address(bus_address)
            .serve_at(MANAGER_PATH, fdo::ObjectManager)
            .serve_at(
                MANAGER_PATH,
                MockManager {
                    modems: modems.clone(),
                },
            )
            .name(SERVICE_NAME)
            .build()
            .await?;
        Ok(Self::builder()
            .connection(connection)
            .modems(modems)
            .invalid_state_error_style(invalid_state_error_style)
            .build())
    }

    pub async fn add_audio_gateway(
        &self,
        name: &str,
        phone_address: &str,
    ) -> zbus::Result<OwnedObjectPath> {
        let path = OwnedObjectPath::try_from(format!("{MANAGER_PATH}/{name}"))?;
        let object_server = self.connection.object_server();
        object_server.at(&path, fdo::ObjectManager).await?;
        object_server
            .at(
                &path,
                MockAudioGateway {
                    address: phone_address.to_owned(),
                },
            )
            .await?;
        self.modems.lock().await.push(path.clone());
        let emitter = SignalEmitter::new(&self.connection, MANAGER_PATH)?;
        MockManager::modem_added(&emitter, path.as_ref(), HashMap::new()).await?;
        Ok(path)
    }

    pub async fn remove_audio_gateway(&self, audio_gateway: &OwnedObjectPath) -> zbus::Result<()> {
        let object_server = self.connection.object_server();
        object_server
            .remove::<MockAudioGateway, _>(audio_gateway)
            .await?;
        object_server
            .remove::<fdo::ObjectManager, _>(audio_gateway)
            .await?;
        self.modems
            .lock()
            .await
            .retain(|modem| modem != audio_gateway);
        let emitter = SignalEmitter::new(&self.connection, MANAGER_PATH)?;
        MockManager::modem_removed(&emitter, audio_gateway.as_ref()).await?;
        Ok(())
    }

    pub async fn add_call(
        &self,
        audio_gateway: &OwnedObjectPath,
        call_name: &str,
        state: CallState,
        line_identification: &str,
    ) -> zbus::Result<OwnedObjectPath> {
        let path = OwnedObjectPath::try_from(format!("{}/{call_name}", audio_gateway.as_str()))?;
        self.connection
            .object_server()
            .at(
                &path,
                MockCall::builder()
                    .state(state)
                    .line_identification(line_identification.to_owned())
                    .invalid_state_error_style(self.invalid_state_error_style)
                    .build(),
            )
            .await?;
        Ok(path)
    }

    pub async fn set_call_state(
        &self,
        call: &OwnedObjectPath,
        state: CallState,
    ) -> zbus::Result<()> {
        let interface_reference = self
            .connection
            .object_server()
            .interface::<_, MockCall>(call)
            .await?;
        let mut mock_call = interface_reference.get_mut().await;
        mock_call.state = state;
        mock_call
            .state_changed(interface_reference.signal_emitter())
            .await
    }

    pub async fn remove_call(&self, call: &OwnedObjectPath) -> zbus::Result<()> {
        self.connection
            .object_server()
            .remove::<MockCall, _>(call)
            .await?;
        Ok(())
    }

    pub async fn shut_down(self) -> zbus::Result<()> {
        self.connection.graceful_shutdown().await;
        Ok(())
    }
}
