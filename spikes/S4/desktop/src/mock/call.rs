use zbus::message::Header;
use zbus::object_server::SignalEmitter;
use zbus::{DBusError, ObjectServer, fdo, interface};

use super::error_style::InvalidStateErrorStyle;
use crate::call_state::CallState;
use crate::names::INVALID_STATE_ERROR_NAME;

#[derive(Debug, DBusError)]
#[zbus(prefix = "org.pipewire.Telephony.Error")]
pub(crate) enum MockCallError {
    #[zbus(error)]
    Bus(zbus::Error),
    InvalidState(String),
}

#[derive(bon::Builder)]
pub(crate) struct MockCall {
    pub(crate) state: CallState,
    pub(crate) line_identification: String,
    pub(crate) invalid_state_error_style: InvalidStateErrorStyle,
}

impl MockCall {
    fn invalid_state(&self) -> MockCallError {
        match self.invalid_state_error_style {
            InvalidStateErrorStyle::NamedError => {
                MockCallError::InvalidState("call is not incoming".to_owned())
            }
            InvalidStateErrorStyle::FailedWithText => MockCallError::Bus(zbus::Error::FDO(
                Box::new(fdo::Error::Failed(INVALID_STATE_ERROR_NAME.to_owned())),
            )),
        }
    }
}

#[interface(name = "org.pipewire.Telephony.Call1")]
impl MockCall {
    async fn answer(
        &mut self,
        #[zbus(signal_emitter)] emitter: SignalEmitter<'_>,
    ) -> Result<(), MockCallError> {
        if self.state != CallState::Incoming {
            return Err(self.invalid_state());
        }
        self.state = CallState::Active;
        self.state_changed(&emitter).await?;
        Ok(())
    }

    async fn hangup(
        &mut self,
        #[zbus(signal_emitter)] emitter: SignalEmitter<'_>,
        #[zbus(header)] header: Header<'_>,
        #[zbus(object_server)] object_server: &ObjectServer,
    ) -> Result<(), MockCallError> {
        self.state = CallState::Disconnected;
        self.state_changed(&emitter).await?;
        if let Some(path) = header.path() {
            let object_server = object_server.clone();
            let path = path.to_owned();
            tokio::spawn(async move {
                let _ = object_server.remove::<MockCall, _>(path).await;
            });
        }
        Ok(())
    }

    #[zbus(property)]
    fn state(&self) -> String {
        self.state.to_wire().to_owned()
    }

    #[zbus(property)]
    fn line_identification(&self) -> String {
        self.line_identification.clone()
    }

    #[zbus(property)]
    fn multiparty(&self) -> bool {
        false
    }
}
