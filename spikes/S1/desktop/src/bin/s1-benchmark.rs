use std::process::ExitCode;

use clap::Parser;
use wdt_spike_s1::measurement::{
    BenchmarkRun, HANDSHAKE_SAMPLE_COUNT, HASHED_BYTES, TRANSPORT_MESSAGE_COUNT, median_of,
    run_benchmark,
};

#[derive(Parser)]
#[command(name = "s1-benchmark")]
struct CommandLine {
    #[arg(long, default_value_t = 9)]
    runs: usize,
}

fn main() -> ExitCode {
    let command_line = CommandLine::parse();
    match collect_runs(command_line.runs) {
        Ok(runs) => {
            print_report(&runs);
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("s1-benchmark failed: {error}");
            ExitCode::FAILURE
        }
    }
}

fn collect_runs(run_count: usize) -> Result<Vec<BenchmarkRun>, wdt_spike_s1::error::SpikeError> {
    (0..run_count).map(|_| run_benchmark()).collect()
}

fn print_report(runs: &[BenchmarkRun]) {
    println!("cpu {}", processor_model());
    println!(
        "runs {} transportMessages {} hashedBytes {} handshakeSamples {}",
        runs.len(),
        TRANSPORT_MESSAGE_COUNT,
        HASHED_BYTES,
        HANDSHAKE_SAMPLE_COUNT
    );
    print_row("transport-encrypt MiB/s", runs, |run| {
        run.transport_encrypt_mebibytes_per_second
    });
    print_row("transport-decrypt MiB/s", runs, |run| {
        run.transport_decrypt_mebibytes_per_second
    });
    print_row("transport-encrypt-plus-decrypt MiB/s", runs, |run| {
        run.transport_round_trip_mebibytes_per_second
    });
    print_row("blake3 MiB/s", runs, |run| run.blake3_mebibytes_per_second);
    print_row("handshake-setup-both-sides microseconds", runs, |run| {
        run.handshake_setup_median_microseconds
    });
    print_row("handshake-in-memory microseconds", runs, |run| {
        run.in_memory_handshake_median_microseconds
    });
    print_row("handshake-loopback-tcp microseconds", runs, |run| {
        run.loopback_handshake_median_microseconds
    });
}

fn print_row(label: &str, runs: &[BenchmarkRun], selector: impl Fn(&BenchmarkRun) -> f64) {
    let values: Vec<f64> = runs.iter().map(selector).collect();
    let minimum = values.iter().copied().fold(f64::INFINITY, f64::min);
    let maximum = values.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    println!(
        "{label}: median {:.1} minimum {minimum:.1} maximum {maximum:.1}",
        median_of(&values)
    );
}

fn processor_model() -> String {
    std::fs::read_to_string("/proc/cpuinfo")
        .ok()
        .and_then(|contents| {
            contents
                .lines()
                .find(|line| line.starts_with("model name"))
                .and_then(|line| line.split_once(':'))
                .map(|(_, model)| model.trim().to_string())
        })
        .unwrap_or_else(|| "unknown".to_string())
}
