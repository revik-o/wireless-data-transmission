use std::net::TcpListener;
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::Arc;

use clap::{Parser, Subcommand};
use wdt_spike_s3::contract::BYTES_PER_MEBIBYTE;
use wdt_spike_s3::error::SpikeError;
use wdt_spike_s3::flush_mode::FlushMode;
use wdt_spike_s3::receiver::run_receiver_traced;
use wdt_spike_s3::run_report::RunReport;
use wdt_spike_s3::sender::{SenderSettings, run_sender};
use wdt_spike_s3::trace_writer::TraceWriter;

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
        #[arg(long)]
        trace: Option<PathBuf>,
        #[arg(long)]
        transfer_identifier: Option<String>,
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
        #[arg(long)]
        disable_resume: bool,
        #[arg(long)]
        trace: Option<PathBuf>,
        #[arg(long)]
        transfer_identifier: Option<String>,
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
        RoleCommand::Receive {
            listen,
            output,
            trace,
            transfer_identifier,
        } => {
            let trace = Arc::new(open_trace(trace.as_deref(), transfer_identifier)?);
            let listener = TcpListener::bind(listen)?;
            eprintln!("listening {}", listener.local_addr()?);
            run_receiver_traced(&listener, &output, &trace)
        }
        RoleCommand::Send {
            connect,
            total_mebibytes,
            chunk_mebibytes,
            streams,
            batch,
            flush,
            disable_resume,
            trace,
            transfer_identifier,
        } => run_sender(
            &SenderSettings::builder()
                .address(connect)
                .total_bytes(total_mebibytes * BYTES_PER_MEBIBYTE)
                .chunk_bytes(chunk_mebibytes * (BYTES_PER_MEBIBYTE as u32))
                .stream_count(streams)
                .batch_chunks(batch)
                .flush_mode(flush)
                .resumable(!disable_resume)
                .trace(Arc::new(open_trace(trace.as_deref(), transfer_identifier)?))
                .build(),
        ),
    }
}

fn open_trace(
    path: Option<&Path>,
    transfer_identifier: Option<String>,
) -> Result<TraceWriter, SpikeError> {
    match path {
        Some(path) => TraceWriter::builder()
            .path(path)
            .maybe_transfer_identifier(transfer_identifier)
            .build(),
        None => Ok(TraceWriter::disabled()),
    }
}
