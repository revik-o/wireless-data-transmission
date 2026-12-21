use wdt_spike_s4_telephony::TelephonyClient;
use wdt_spike_s4_telephony::introspection::interface_names;

#[tokio::main]
async fn main() -> std::process::ExitCode {
    match report().await {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("probe failed: {failure}");
            std::process::ExitCode::FAILURE
        }
    }
}

async fn report() -> Result<(), wdt_spike_s4_telephony::TelephonyError> {
    let client = TelephonyClient::connect_session().await?;
    let Some(owner) = client.service_owner().await? else {
        println!("org.pipewire.Telephony present=false");
        return Ok(());
    };
    println!("org.pipewire.Telephony present=true owner={owner}");
    let audio_gateways = client.audio_gateway_paths().await?;
    println!("GetModems count={}", audio_gateways.len());
    for audio_gateway in &audio_gateways {
        println!("GetModems entry={}", audio_gateway.as_str());
    }
    let introspection = client.introspect_manager().await?;
    for interface_name in interface_names(&introspection) {
        println!("Introspect interface={interface_name}");
    }
    Ok(())
}
