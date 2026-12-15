use std::net::TcpListener;
use std::path::PathBuf;
use std::process::ExitCode;

use clap::{Parser, Subcommand};
use wdt_spike_s3::contract::BYTES_PER_MEBIBYTE;
use wdt_spike_s3::error::SpikeError;
use wdt_spike_s3::flush_mode::FlushMode;
use wdt_spike_s3::receiver::run_receiver;
use wdt_spike_s3::run_report::RunReport;
use wdt_spike_s3::sender::{SenderSettings, run_sender};

#[derive(Parser)]
#[command(name = "s3-peer")]
struct CommandLine {
    #[command(subcommand)]
    role: RoleCommand,
}

#[derive(Subcommand)]
enum RoleCommand {
    Receive {
        #[arg(long)]
        listen: String,
        #[arg(long)]
        output: PathBuf,
    },
    Send {
        #[arg(long)]
        connect: String,
        #[arg(long)]
        total_mebibytes: u64,
        #[arg(long)]
        chunk_mebibytes: u32,
        #[arg(long)]
        streams: u16,
        #[arg(long)]
        batch: u32,
        #[arg(long, value_enum)]
        flush: FlushMode,
    },
}

fn main() -> ExitCode {
    let command_line = CommandLine::parse();
    match run(command_line.role) {
        Ok(report) => match report.to_json_line() {
            Ok(line) => {
                println!("{line}");
                println!("ok");
                ExitCode::SUCCESS
            }
            Err(error) => fail(&error),
        },
        Err(error) => fail(&error),
    }
}

fn fail(error: &SpikeError) -> ExitCode {
    eprintln!("s3-peer failed: {error}");
    ExitCode::FAILURE
}

fn run(role: RoleCommand) -> Result<RunReport, SpikeError> {
    match role {
        RoleCommand::Receive { listen, output } => {
            let listener = TcpListener::bind(listen)?;
            eprintln!("listening {}", listener.local_addr()?);
            run_receiver(&listener, &output)
        }
        RoleCommand::Send {
            connect,
            total_mebibytes,
            chunk_mebibytes,
            streams,
            batch,
            flush,
        } => run_sender(
            &SenderSettings::builder()
                .address(connect)
                .total_bytes(total_mebibytes * BYTES_PER_MEBIBYTE)
                .chunk_bytes(chunk_mebibytes * (BYTES_PER_MEBIBYTE as u32))
                .stream_count(streams)
                .batch_chunks(batch)
                .flush_mode(flush)
                .build(),
        ),
    }
}
