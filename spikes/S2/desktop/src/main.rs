use std::process::ExitCode;
use std::time::Duration;

use clap::{Args, Parser, Subcommand};
use serde::Serialize;
use wdt_spike_s2::beacon::Beacon;
use wdt_spike_s2::beacon_announcer::{AnnounceRoute, AnnounceSettings, announce};
use wdt_spike_s2::beacon_listener::{BeaconListener, ListenerSettings};
use wdt_spike_s2::discovery_constants::DISCOVERY_PORT;
use wdt_spike_s2::error::DiscoveryError;
use wdt_spike_s2::fingerprint_generator::random_fingerprint;
use wdt_spike_s2::interface_catalog::discover_interfaces;

#[derive(Parser)]
#[command(name = "s2-peer")]
struct Arguments {
    #[command(subcommand)]
    command: Command,
}

#[derive(Args, Clone)]
struct PeerIdentity {
    #[arg(long, default_value_t = DISCOVERY_PORT)]
    discovery_port: u16,
    #[arg(long, default_value = "s2-peer")]
    device_name: String,
    #[arg(long)]
    fingerprint: Option<String>,
    #[arg(long, default_value_t = 47002)]
    tcp_port: u16,
}

#[derive(Subcommand)]
enum Command {
    Listen {
        #[arg(long)]
        seconds: u64,
        #[arg(long)]
        skip_group_join: bool,
        #[arg(long)]
        receive_unjoined_groups: bool,
        #[command(flatten)]
        identity: PeerIdentity,
    },
    Announce {
        #[arg(long)]
        count: usize,
        #[arg(long)]
        broadcast: bool,
        #[arg(long)]
        query: bool,
        #[command(flatten)]
        identity: PeerIdentity,
    },
}

#[derive(Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
struct ReadyLine<'a> {
    event: &'static str,
    port: u16,
    fingerprint: &'a str,
    joined_interfaces: &'a [String],
    failed_interfaces: &'a [String],
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SummaryLine<'a, T: Serialize> {
    event: &'static str,
    #[serde(flatten)]
    details: &'a T,
}

#[derive(Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
struct AnnouncedLine {
    event: &'static str,
    sent_count: usize,
    connection_reset_ignored_count: usize,
    interface_count: usize,
}

fn print_json(value: &impl Serialize) {
    if let Ok(line) = serde_json::to_string(value) {
        println!("{line}");
    }
}

fn own_beacon(identity: &PeerIdentity) -> Beacon {
    Beacon::builder()
        .device_name(identity.device_name.clone())
        .fingerprint(
            identity
                .fingerprint
                .clone()
                .unwrap_or_else(random_fingerprint),
        )
        .tcp_port(identity.tcp_port)
        .build()
}

fn run(command: Command) -> Result<(), DiscoveryError> {
    let interfaces = discover_interfaces()?;
    match command {
        Command::Listen {
            seconds,
            skip_group_join,
            receive_unjoined_groups,
            identity,
        } => {
            let beacon = own_beacon(&identity);
            let fingerprint = beacon.fingerprint.clone();
            let listener = BeaconListener::bind(
                ListenerSettings::builder()
                    .port(identity.discovery_port)
                    .own_beacon(beacon)
                    .interfaces(interfaces)
                    .should_join_group(!skip_group_join)
                    .should_receive_unjoined_groups(receive_unjoined_groups)
                    .build(),
            )?;
            print_json(
                &ReadyLine::builder()
                    .event("ready")
                    .port(listener.local_port()?)
                    .fingerprint(&fingerprint)
                    .joined_interfaces(&listener.membership().joined_interfaces)
                    .failed_interfaces(&listener.membership().failed_interfaces)
                    .build(),
            );
            let summary = listener.run_for(Duration::from_secs(seconds), print_json)?;
            print_json(&SummaryLine {
                event: "summary",
                details: &summary,
            });
        }
        Command::Announce {
            count,
            broadcast,
            query,
            identity,
        } => {
            if interfaces.is_empty() {
                return Err(DiscoveryError::NoUsableInterface);
            }
            let interface_count = interfaces.len();
            let route = if broadcast {
                AnnounceRoute::SubnetBroadcast
            } else {
                AnnounceRoute::Multicast
            };
            let report = announce(
                &AnnounceSettings::builder()
                    .port(identity.discovery_port)
                    .own_beacon(own_beacon(&identity))
                    .interfaces(interfaces)
                    .count(count)
                    .route(route)
                    .should_send_query(query)
                    .build(),
                print_json,
            )?;
            print_json(
                &AnnouncedLine::builder()
                    .event("announced")
                    .sent_count(report.sent_count)
                    .connection_reset_ignored_count(report.connection_reset_ignored_count)
                    .interface_count(interface_count)
                    .build(),
            );
        }
    }
    Ok(())
}

fn main() -> ExitCode {
    match run(Arguments::parse().command) {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
