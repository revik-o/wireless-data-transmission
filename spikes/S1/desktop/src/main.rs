use std::io::Write;
use std::process::ExitCode;

use clap::{Parser, Subcommand};
use wdt_spike_s1::error::SpikeError;
use wdt_spike_s1::hexadecimal::encode_lowercase;
use wdt_spike_s1::peer_session::{SessionReport, bind_listener, run_initiator, run_responder};

#[derive(Parser)]
#[command(name = "s1-peer")]
struct CommandLine {
    #[command(subcommand)]
    role: RoleCommand,
}

#[derive(Subcommand)]
enum RoleCommand {
    Respond {
        #[arg(long)]
        listen: String,
    },
    Initiate {
        #[arg(long)]
        connect: String,
    },
}

fn main() -> ExitCode {
    let command_line = CommandLine::parse();
    match run(command_line.role) {
        Ok(session_report) => {
            print_success(&session_report);
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("s1-peer failed: {error}");
            ExitCode::FAILURE
        }
    }
}

fn run(role: RoleCommand) -> Result<SessionReport, SpikeError> {
    match role {
        RoleCommand::Respond { listen } => {
            let (listener, local_address) = bind_listener(listen)?;
            eprintln!("listening {local_address}");
            run_responder(&listener)
        }
        RoleCommand::Initiate { connect } => run_initiator(connect),
    }
}

fn print_success(session_report: &SessionReport) {
    let mut standard_output = std::io::stdout().lock();
    let _ = writeln!(
        standard_output,
        "handshake-hash {}",
        encode_lowercase(&session_report.handshake_hash)
    );
    let _ = writeln!(standard_output, "ok");
    let _ = standard_output.flush();
}
