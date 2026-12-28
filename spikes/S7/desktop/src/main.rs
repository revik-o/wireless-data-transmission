mod cases;
mod connection;
mod recipes;
mod studies;
mod system;
mod verdict;
#[cfg(windows)]
#[allow(unsafe_code)]
mod windows_calls;

use std::time::Duration;

use cases::Runner;
use recipes::Behaviour;

const WHOLE_RUN_LIMIT: Duration = Duration::from_secs(870);
const SHORT_LIMIT: Duration = Duration::from_secs(40);
const CAPACITY_LIMIT: Duration = Duration::from_secs(60);

fn main() {
    let mut long_seconds = 600;
    let mut pool_seconds = 60;
    let mut plants = Vec::new();
    let mut arguments = std::env::args().skip(1);
    while let Some(argument) = arguments.next() {
        let value = arguments.next().unwrap_or_default();
        match (argument.as_str(), value.parse()) {
            ("--plant", _) => plants.push(value),
            ("--long-seconds", Ok(seconds)) => long_seconds = seconds,
            ("--pool-seconds", Ok(seconds)) => pool_seconds = seconds,
            _ => {
                eprintln!("usage: [--long-seconds N] [--pool-seconds N] [--plant hang|panic|error:CASE]...");
                std::process::exit(64);
            }
        }
    }
    println!(
        "probe system={} architecture={} written={} counters={} memory={} long_seconds={long_seconds} plants={plants:?}",
        std::env::consts::OS,
        std::env::consts::ARCH,
        connection::WRITTEN,
        system::COUNTER_SOURCE,
        system::MEMORY_SOURCE,
    );
    let mut runner = Runner::new(WHOLE_RUN_LIMIT, plants);
    let pool_wait = Duration::from_secs(pool_seconds);
    for group in studies::MEMORY_GROUPS {
        let running = runner.start(group.name, pool_wait + SHORT_LIMIT, move || studies::memory(group, pool_wait));
        runner.finish(running);
    }
    let long_time = Duration::from_secs(long_seconds);
    let long = runner.start("long", long_time + CAPACITY_LIMIT, move || studies::long(long_time));
    let mut silent = Vec::new();
    for recipe in 0..=5 {
        for behaviour in [Behaviour::NeverEnds, Behaviour::EndedBefore, Behaviour::EndsDuringWait] {
            let name = format!("silent-recipe-{recipe}-{}", behaviour.name());
            silent.push(runner.start(&name, SHORT_LIMIT, move || recipes::silent(recipe, behaviour)));
        }
    }
    silent.into_iter().for_each(|running| runner.finish(running));
    let honest: Vec<_> = (1..=5)
        .map(|recipe| runner.start(&format!("honest-recipe-{recipe}"), SHORT_LIMIT, move || recipes::honest(recipe)))
        .collect();
    honest.into_iter().for_each(|running| runner.finish(running));
    let counters: Vec<_> = studies::COUNTED_PEERS
        .into_iter()
        .map(|peer| runner.start(&format!("counters-{peer}"), SHORT_LIMIT, move || studies::counters(peer)))
        .collect();
    counters.into_iter().for_each(|running| runner.finish(running));
    for send_buffer in [None, Some(connection::SMALL_SEND_BUFFER)] {
        for write_bytes in [19, 1_200, 65_535] {
            let name = format!("capacity-{}-{write_bytes}", if send_buffer.is_some() { "8-kib" } else { "default" });
            let running = runner.start(&name, CAPACITY_LIMIT, move || studies::capacity(send_buffer, write_bytes));
            runner.finish(running);
        }
    }
    runner.finish(long);
    let measured_everything = verdict::print_summary(&runner.findings, &runner.unmeasured);
    std::process::exit(i32::from(!measured_everything));
}
