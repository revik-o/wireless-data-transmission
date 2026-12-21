use std::ffi::OsString;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

use tokio::sync::mpsc;
use tokio_stream::Stream;
use tokio_stream::wrappers::ReceiverStream;
use zbus::Connection;
use zbus::connection::Builder;

use crate::spike_error::SpikeError;

pub const APPLICATION_IDENTIFIER: &str = "com.revik.wdt";
const BUS_NAME_SUFFIX: &str = ".SingleInstance";
const INTERFACE_NAME: &str = "org.SingleInstance.DBus";
const METHOD_NAME: &str = "ExecuteCallback";
const SERVICE_UNKNOWN_ERROR_NAME: &str = "org.freedesktop.DBus.Error.ServiceUnknown";
const FORWARD_BUFFER_CAPACITY: usize = 64;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ForwardedLaunch {
    pub arguments: Vec<String>,
    pub working_directory: String,
}

pub fn bus_name() -> String {
    format!("{APPLICATION_IDENTIFIER}{BUS_NAME_SUFFIX}")
}

pub fn object_path() -> String {
    let path = bus_name().replace('.', "/").replace('-', "_");
    if path.starts_with('/') {
        path
    } else {
        format!("/{path}")
    }
}

struct LaunchReceiver {
    sender: mpsc::Sender<ForwardedLaunch>,
}

#[zbus::interface(name = "org.SingleInstance.DBus")]
impl LaunchReceiver {
    async fn execute_callback(&mut self, arguments: Vec<String>, working_directory: String) {
        let _ = self
            .sender
            .send(ForwardedLaunch {
                arguments,
                working_directory,
            })
            .await;
    }
}

pub struct PrimaryInstance {
    connection: Connection,
    launches: Option<mpsc::Receiver<ForwardedLaunch>>,
}

impl PrimaryInstance {
    pub async fn claim(connection_builder: Builder<'static>) -> Result<Self, SpikeError> {
        let (sender, launches) = mpsc::channel(FORWARD_BUFFER_CAPACITY);
        let connection = connection_builder
            .name(bus_name())
            .replace_existing_names(false)
            .allow_name_replacements(false)
            .serve_at(object_path(), LaunchReceiver { sender })
            .build()
            .await?;
        Ok(Self {
            connection,
            launches: Some(launches),
        })
    }

    pub fn subscribe(&mut self) -> Option<impl Stream<Item = ForwardedLaunch> + use<>> {
        self.launches.take().map(ReceiverStream::new)
    }

    pub fn unique_name(&self) -> Option<String> {
        self.connection.unique_name().map(ToString::to_string)
    }
}

pub enum ForwardOutcome {
    Delivered,
    NoRunningInstance,
}

pub async fn forward_to_running_instance(
    connection: &Connection,
    arguments: &[OsString],
    working_directory: &Path,
) -> Result<ForwardOutcome, SpikeError> {
    let lossy_arguments: Vec<String> = arguments
        .iter()
        .map(|argument| argument.to_string_lossy().into_owned())
        .collect();
    let lossy_working_directory = String::from_utf8_lossy(working_directory.as_os_str().as_bytes());
    let outcome = connection
        .call_method(
            Some(bus_name()),
            object_path(),
            Some(INTERFACE_NAME),
            METHOD_NAME,
            &(lossy_arguments, lossy_working_directory.as_ref()),
        )
        .await;
    match outcome {
        Ok(_) => Ok(ForwardOutcome::Delivered),
        Err(zbus::Error::MethodError(name, _, _))
            if name.as_str() == SERVICE_UNKNOWN_ERROR_NAME =>
        {
            Ok(ForwardOutcome::NoRunningInstance)
        }
        Err(zbus::Error::FDO(failure))
            if matches!(*failure, zbus::fdo::Error::ServiceUnknown(_)) =>
        {
            Ok(ForwardOutcome::NoRunningInstance)
        }
        Err(failure) => Err(failure.into()),
    }
}

#[cfg(test)]
mod tests {
    use super::{bus_name, object_path};

    #[test]
    fn derives_the_bus_name_and_object_path_like_the_single_instance_plugin() {
        assert_eq!(bus_name(), "com.revik.wdt.SingleInstance");
        assert_eq!(object_path(), "/com/revik/wdt/SingleInstance");
    }
}
