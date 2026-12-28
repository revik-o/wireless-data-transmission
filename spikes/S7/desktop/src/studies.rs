use std::io::{self, Read};
use std::net::{Shutdown, SocketAddr, TcpStream};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::{Duration, Instant};

use socket2::SockRef;

use crate::connection::{self, LARGE_SEND_BUFFER, Pair, SMALL_SEND_BUFFER, WRITTEN};
use crate::recipes::{Behaviour, close_by_recipe, write_all_eight, yes_text};
use crate::system;
use crate::verdict::Finding;

const MEMORY_CONNECTIONS: usize = 100;
const CAPACITY_STOP: usize = 64 << 20;
pub const COUNTED_PEERS: [&str; 4] = ["reads-at-once", "never-reads", "reads-slowly-then-stops", "resets"];

#[derive(Clone, Copy)]
pub struct MemoryGroup {
    pub name: &'static str,
    send_buffer: usize,
    write_bytes: usize,
    bytes_each: usize,
}

pub const MEMORY_GROUPS: [MemoryGroup; 2] = [
    MemoryGroup { name: "memory-1-mib", send_buffer: LARGE_SEND_BUFFER, write_bytes: 65_535, bytes_each: 1 << 20 },
    MemoryGroup { name: "memory-8-kib", send_buffer: SMALL_SEND_BUFFER, write_bytes: 19, bytes_each: CAPACITY_STOP },
];

fn states_of(connections: &[(SocketAddr, SocketAddr)]) -> io::Result<String> {
    let table = system::socket_table()?;
    let mut counts = std::collections::BTreeMap::new();
    for addresses in connections {
        let state = table.iter().find(|entry| entry.0 == *addresses).map_or("gone", |entry| entry.1.as_str());
        *counts.entry(state.to_owned()).or_insert(0) += 1;
    }
    Ok(format!("{counts:?}").replace(' ', ""))
}

pub fn memory(group: MemoryGroup, wait: Duration) -> io::Result<Vec<Finding>> {
    let before = system::kernel_memory_bytes()?;
    let pairs = (0..MEMORY_CONNECTIONS).map(|_| Pair::open(Some(group.send_buffer))).collect::<io::Result<Vec<_>>>()?;
    let mut accepted = [0; MEMORY_CONNECTIONS];
    let mut last_progress = Instant::now();
    while last_progress.elapsed() < Duration::from_millis(500) {
        for (pair, total) in pairs.iter().zip(&mut accepted) {
            let count =
                connection::accept_writes(&pair.ours, group.write_bytes, group.bytes_each - *total, Duration::ZERO)?;
            *total += count;
            if count > 0 {
                last_progress = Instant::now();
            }
        }
        thread::sleep(Duration::from_millis(5));
    }
    let mut held = 0;
    let mut connections = Vec::new();
    let mut peers = Vec::new();
    for pair in pairs {
        connections.push(pair.addresses()?);
        held += system::bytes_received(&pair.peer, 0)?;
        pair.ours.shutdown(Shutdown::Write)?;
        SockRef::from(&pair.ours).set_linger(Some(Duration::ZERO))?;
        peers.push(pair.peer);
    }
    let right_after = system::kernel_memory_bytes()?;
    let states_right_after = states_of(&connections)?;
    thread::sleep(wait);
    let later = system::kernel_memory_bytes()?;
    let states_later = states_of(&connections)?;
    drop(peers);
    thread::sleep(Duration::from_secs(5));
    let accepted: usize = accepted.iter().sum();
    let on_our_side = (accepted as u64).saturating_sub(held);
    println!(
        "result case={} connections={MEMORY_CONNECTIONS} precondition={} accepted={accepted} peers_held={held} \
         on_our_side={on_our_side} memory_before={before} memory_right_after={right_after} memory_after_{}s={later} \
         growth_right_after={} growth_later={} states_right_after={states_right_after} states_later={states_later} \
         note=the-unread-buffers-of-the-peers-are-included",
        group.name,
        if on_our_side > 0 { "reached" } else { "not-reached" },
        wait.as_secs(),
        i128::from(right_after) - i128::from(before),
        i128::from(later) - i128::from(before),
    );
    Ok(if on_our_side > 0 { Vec::new() } else { vec![Finding::Unreached(group.name.to_owned())] })
}

pub fn capacity(send_buffer: Option<usize>, write_bytes: usize) -> io::Result<Vec<Finding>> {
    let pair = Pair::open(send_buffer)?;
    let effective = SockRef::from(&pair.ours).send_buffer_size()?;
    let accepted = connection::accept_writes(&pair.ours, write_bytes, CAPACITY_STOP, Duration::from_secs(1))?;
    let held = system::bytes_received(&pair.peer, 0)?;
    let on_our_side = (accepted as u64).saturating_sub(held);
    let asked = send_buffer.map_or_else(|| "default".to_owned(), |bytes| bytes.to_string());
    println!(
        "result case=capacity send_buffer={asked} effective_send_buffer={effective} write_bytes={write_bytes} \
         precondition={} accepted={accepted} peer_held={held} on_our_side={on_our_side} stopped={}",
        if on_our_side > 0 { "reached" } else { "not-reached" },
        if accepted >= CAPACITY_STOP { "at-64-mib" } else { "nothing-more-accepted-for-1s" },
    );
    Ok(match (on_our_side > 0, send_buffer) {
        (false, _) => vec![Finding::Unreached(format!("capacity-{asked}-{write_bytes}"))],
        (true, Some(_)) => vec![Finding::SmallBufferHolds { write_bytes, on_our_side }],
        (true, None) => Vec::new(),
    })
}

fn read_slowly(mut peer: TcpStream, read: &AtomicUsize) {
    let started = Instant::now();
    let mut buffer = [0; 256];
    while started.elapsed() < Duration::from_secs(5) && peer.read_exact(&mut buffer).is_ok() {
        read.fetch_add(buffer.len(), Ordering::SeqCst);
        thread::sleep(Duration::from_millis(50));
    }
}

pub fn counters(kind: &'static str) -> io::Result<Vec<Finding>> {
    let pair = Pair::open(Some(LARGE_SEND_BUFFER))?;
    let read = Arc::new(AtomicUsize::new(0));
    let describe = |time: u128, peer_has: &str, answer: bool| -> io::Result<String> {
        let now = system::counters(&pair.ours);
        let text = match &now {
            Ok(now) => format!(
                "state={} in_flight={} out={:?} retransmitted={:?} window={:?}",
                now.state, now.unacknowledged, now.bytes_out, now.retransmitted, now.send_window
            ),
            Err(error) => format!("call-failed=\"{error}\""),
        };
        let line = format!("counters peer={kind} ms={time} {text} peer_in={peer_has} answer={answer}");
        Ok(line)
    };
    println!("{} moment=before-the-first-write", describe(0, "0", false)?);
    let accepted = write_all_eight(&pair.ours)?;
    let started = Instant::now();
    let held_at_start = system::bytes_received(&pair.peer, 0)?;
    let mut peer = Some(pair.peer.try_clone()?);
    let reader_count = Arc::clone(&read);
    match (kind, pair.peer.try_clone()?) {
        ("reads-at-once", reader) => {
            thread::spawn(move || connection::read_until_the_end(&reader, Duration::from_secs(8), &reader_count));
        }
        ("reads-slowly-then-stops", reader) => {
            thread::spawn(move || read_slowly(reader, &reader_count));
        }
        _ => {}
    }
    drop(pair.peer);
    let mut first_yes = None;
    let mut previous = String::new();
    let mut lines = 0;
    let mut last_line = String::new();
    let mut last_peer_has = held_at_start;
    while started.elapsed() < Duration::from_secs(8) {
        if kind == "resets"
            && started.elapsed() >= Duration::from_secs(1)
            && let Some(resetting) = peer.take()
        {
            SockRef::from(&resetting).set_linger(Some(Duration::ZERO))?;
            println!("counters peer={kind} ms={} moment=the-peer-resets", started.elapsed().as_millis());
        }
        let answer = system::everything_is_acknowledged(&pair.ours, WRITTEN);
        let peer_has = match &peer {
            Some(peer) => Some(system::bytes_received(peer, read.load(Ordering::SeqCst))?),
            None => None,
        };
        last_peer_has = peer_has.unwrap_or(last_peer_has);
        let peer_text = peer_has.map_or_else(|| "reset".to_owned(), |bytes| bytes.to_string());
        let time = started.elapsed().as_millis();
        let line = describe(time, &peer_text, answer)?;
        let without_time_and_peer =
            line.split(' ').filter(|word| !word.starts_with("ms=") && !word.starts_with("peer_in="));
        let key = without_time_and_peer.collect::<Vec<_>>().join(" ");
        if key != previous {
            previous = key;
            lines += 1;
            if lines <= 150 {
                println!("{line}");
            }
        }
        last_line = line;
        if answer && first_yes.is_none() {
            first_yes = Some((time, peer_has));
        }
        thread::sleep(Duration::from_millis(5));
    }
    println!(
        "{last_line} moment=the-last-reading last_peer_in={last_peer_has} changes_left_out={}",
        lines.max(150) - 150
    );
    let too_early = first_yes.is_some_and(|(_, peer_has)| peer_has.is_some_and(|bytes| bytes < WRITTEN as u64));
    let reached = accepted == WRITTEN && held_at_start < WRITTEN as u64;
    println!(
        "result case=counters peer={kind} precondition={} accepted={accepted} peer_held_at_start={held_at_start} \
         changes={lines} first_yes_ms={} peer_in_at_first_yes={} yes_too_early={too_early}",
        if reached { "reached" } else { "not-reached" },
        first_yes.map_or_else(|| "never".to_owned(), |(time, _)| time.to_string()),
        first_yes.and_then(|(_, peer_has)| peer_has).map_or_else(|| "none".to_owned(), |bytes| bytes.to_string()),
    );
    let finding = if reached { Finding::Counted } else { Finding::Unreached(format!("counters-{kind}")) };
    Ok([Some(finding), too_early.then_some(Finding::EarlyYes)].into_iter().flatten().collect())
}

struct Watched {
    name: &'static str,
    addresses: (SocketAddr, SocketAddr),
    peer: TcpStream,
    state: Option<String>,
    path: String,
}

pub fn long(total: Duration) -> io::Result<Vec<Finding>> {
    let mut watched = Vec::new();
    let mut unreached = Vec::new();
    let mut open = None;
    let cases = [
        ("recipe-1-never-ends", Some((1, Behaviour::NeverEnds))),
        ("recipe-1-ended-before", Some((1, Behaviour::EndedBefore))),
        ("recipe-5-peer-has-everything", Some((5, Behaviour::NeverEnds))),
        ("open-silent", None),
    ];
    for (name, close) in cases {
        let Pair { ours, peer } = Pair::open(Some(LARGE_SEND_BUFFER))?;
        let addresses = (ours.local_addr()?, ours.peer_addr()?);
        let accepted = write_all_eight(&ours)?;
        let has_everything = name == "recipe-5-peer-has-everything";
        let read = AtomicUsize::new(0);
        if has_everything {
            peer.set_read_timeout(Some(Duration::from_secs(5)))?;
            (&peer).read_exact(&mut vec![0; WRITTEN])?;
            read.store(WRITTEN, Ordering::SeqCst);
        }
        let (peer_held, yes) = match close {
            Some((recipe, behaviour)) => {
                let closed = close_by_recipe(recipe, ours, &peer, behaviour, &read)?;
                (closed.peer_held, closed.yes)
            }
            None => {
                let held = system::bytes_received(&peer, 0)?;
                open = Some(ours);
                (held, None)
            }
        };
        let path = match (close, yes) {
            (None, _) => "left-open".to_owned(),
            (Some((5, _)), Some(_)) => format!("end-after-yes={}", yes_text(yes)),
            (Some((5, _)), None) => "abort-without-the-end,no-yes-came".to_owned(),
            _ => "recipe-1".to_owned(),
        };
        let reached =
            accepted == WRITTEN && has_everything == (peer_held >= WRITTEN as u64) && has_everything == yes.is_some();
        println!(
            "long case={name} precondition={} accepted={accepted} peer_held={peer_held} path={path}",
            if reached { "reached" } else { "not-reached" }
        );
        if !reached {
            unreached.push(Finding::Unreached(format!("long-{name}")));
        }
        watched.push(Watched { name, addresses, peer, state: None, path });
    }
    let started = Instant::now();
    for tick in 0.. {
        let table = system::socket_table()?;
        let seconds = started.elapsed().as_secs();
        for one in &mut watched {
            let state = table.iter().find(|entry| entry.0 == one.addresses).map_or("gone", |entry| entry.1.as_str());
            if one.state.as_deref() != Some(state) {
                println!("long case={} seconds={seconds} state={state}", one.name);
                one.state = Some(state.to_owned());
            }
        }
        if tick % 6 == 0
            && let Some(ours) = &open
        {
            match system::counters(ours) {
                Ok(now) => println!(
                    "long case=open-silent seconds={seconds} state={} in_flight={} out={:?} retransmitted={:?} window={:?}",
                    now.state, now.unacknowledged, now.bytes_out, now.retransmitted, now.send_window
                ),
                Err(error) => println!("long case=open-silent seconds={seconds} call-failed=\"{error}\""),
            }
        }
        if started.elapsed() >= total {
            break;
        }
        thread::sleep(Duration::from_secs(10).min(total.saturating_sub(started.elapsed())));
    }
    for one in &watched {
        let reading = connection::read_until_the_end(&one.peer, Duration::from_secs(5), &AtomicUsize::new(0))?;
        println!(
            "result case=long connection={} path={} seconds={} last_state={} peer_can_still_read={} peer_end={}",
            one.name,
            one.path,
            started.elapsed().as_secs(),
            one.state.as_deref().unwrap_or("unknown"),
            reading.bytes,
            reading.end
        );
    }
    drop(open);
    Ok(unreached)
}
