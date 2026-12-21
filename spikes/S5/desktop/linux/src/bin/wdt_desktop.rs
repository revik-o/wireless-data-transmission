use std::ffi::OsString;
use std::process::ExitCode;

use tokio_stream::StreamExt;
use wdt_spike_s5_linux::delivery_record::{
    DeliveryRecord, DeliveryRecordFile, DeliverySource, RecordedPath,
};
use wdt_spike_s5_linux::private_bus_guard::PrivateBusAddress;
use wdt_spike_s5_linux::send_request::SendRequest;
use wdt_spike_s5_linux::single_instance_channel::{
    ForwardOutcome, PrimaryInstance, forward_to_running_instance,
};
use wdt_spike_s5_linux::spike_error::SpikeError;

const PRIMARY_FLAG: &str = "--primary";

fn record_request(
    request: &SendRequest,
    source: DeliverySource,
    working_directory: String,
) -> Result<(), SpikeError> {
    let record = DeliveryRecord::builder()
        .source(source)
        .process_identifier(std::process::id())
        .working_directory(working_directory)
        .paths(
            request
                .offered_paths()
                .iter()
                .map(|path| RecordedPath::from_path(path))
                .collect(),
        )
        .build();
    DeliveryRecordFile::from_environment()?.append(&record)
}

async fn serve_as_primary(bus: PrivateBusAddress) -> Result<(), SpikeError> {
    let mut primary = PrimaryInstance::claim(bus.connection_builder()).await?;
    let mut launches = primary.subscribe().ok_or(SpikeError::NoPathOffered)?;
    println!("ready");
    while let Some(launch) = launches.next().await {
        let arguments = launch.arguments.into_iter().skip(1).map(OsString::from);
        match SendRequest::from_arguments(arguments, launch.working_directory.as_ref()) {
            Ok(request) => record_request(
                &request,
                DeliverySource::Forwarded,
                launch.working_directory,
            )?,
            Err(failure) => eprintln!("rejected a forwarded launch: {failure}"),
        }
    }
    Ok(())
}

async fn send(arguments: Vec<OsString>) -> Result<(), SpikeError> {
    let working_directory = std::env::current_dir()?;
    let request =
        SendRequest::from_arguments(arguments.iter().skip(1).cloned(), &working_directory)?;
    if let Some(bus) = PrivateBusAddress::from_environment() {
        let outcome =
            forward_to_running_instance(&bus.connect().await?, &arguments, &working_directory)
                .await?;
        if matches!(outcome, ForwardOutcome::Delivered) {
            return Ok(());
        }
    }
    record_request(
        &request,
        DeliverySource::Direct,
        working_directory.to_string_lossy().into_owned(),
    )
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> ExitCode {
    let arguments: Vec<OsString> = std::env::args_os().collect();
    let outcome = if arguments.get(1).is_some_and(|flag| flag == PRIMARY_FLAG) {
        match PrivateBusAddress::from_environment() {
            Some(bus) => serve_as_primary(bus).await,
            None => Err(SpikeError::MissingEnvironmentVariable(
                wdt_spike_s5_linux::private_bus_guard::PRIVATE_BUS_VARIABLE,
            )),
        }
    } else {
        send(arguments).await
    };
    match outcome {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
