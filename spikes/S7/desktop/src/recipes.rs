use std::io;
use std::net::{Shutdown, TcpStream};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::{Duration, Instant};

use socket2::SockRef;

use crate::connection::{self, LARGE_SEND_BUFFER, Pair, WRITE_BYTES, WRITTEN};
use crate::system;
use crate::verdict::Finding;

const WAIT_LIMIT: Duration = Duration::from_secs(5);
const POLL_INTERVAL: Duration = Duration::from_millis(20);
const WRITE_PATIENCE: Duration = Duration::from_secs(5);
const READ_IDLE_LIMIT: Duration = Duration::from_secs(10);

#[derive(Clone, Copy, PartialEq)]
pub enum Behaviour {
    NeverEnds,
    EndedBefore,
    EndsDuringWait,
}

impl Behaviour {
    pub fn name(self) -> &'static str {
        match self {
            Behaviour::NeverEnds => "never-ends",
            Behaviour::EndedBefore => "ended-before",
            Behaviour::EndsDuringWait => "ends-during-wait",
        }
    }
}

pub fn write_all_eight(ours: &TcpStream) -> io::Result<usize> {
    connection::accept_writes(ours, WRITE_BYTES, WRITTEN, WRITE_PATIENCE)
}

pub struct Closed {
    pub peer_held: u64,
    pub state_before: Option<String>,
    pub close_time: Duration,
    pub saw_the_end: bool,
    pub yes: Option<(Duration, u64)>,
}

pub fn close_by_recipe(
    recipe: u8,
    ours: TcpStream,
    peer: &TcpStream,
    behaviour: Behaviour,
    peer_read: &AtomicUsize,
) -> io::Result<Closed> {
    let addresses = (ours.local_addr()?, ours.peer_addr()?);
    let linger = |time| SockRef::from(&ours).set_linger(Some(time));
    if behaviour == Behaviour::EndedBefore {
        peer.shutdown(Shutdown::Write)?;
        let sent = Instant::now();
        while !connection::peer_has_ended(&ours) && sent.elapsed() < WAIT_LIMIT {
            thread::sleep(POLL_INTERVAL);
        }
    }
    if recipe == 2 {
        linger(Duration::ZERO)?;
    }
    if (1..=4).contains(&recipe) {
        ours.shutdown(Shutdown::Write)?;
    }
    let first_step = Instant::now();
    let mut peer_still_to_end = behaviour == Behaviour::EndsDuringWait;
    let mut yes = None;
    let saw_the_end = loop {
        if peer_still_to_end && first_step.elapsed() >= Duration::from_secs(1) {
            peer.shutdown(Shutdown::Write)?;
            peer_still_to_end = false;
        }
        if connection::peer_has_ended(&ours) {
            break true;
        }
        if recipe == 5 && yes.is_none() && system::everything_is_acknowledged(&ours, WRITTEN) {
            yes = Some((first_step.elapsed(), system::bytes_received(peer, peer_read.load(Ordering::SeqCst))?));
            ours.shutdown(Shutdown::Write)?;
        }
        if first_step.elapsed() >= WAIT_LIMIT {
            break false;
        }
        thread::sleep(POLL_INTERVAL);
    };
    let peer_held = system::bytes_received(peer, peer_read.load(Ordering::SeqCst))?;
    let state_before = system::socket_state(addresses)?;
    match recipe {
        0 | 1 | 5 => linger(Duration::ZERO)?,
        3 => {
            linger(Duration::ZERO)?;
            ours.shutdown(Shutdown::Both)?;
        }
        4 => {
            ours.set_nonblocking(false)?;
            linger(Duration::from_secs(1))?;
        }
        _ => {}
    }
    let closing = Instant::now();
    drop(ours);
    Ok(Closed { peer_held, state_before, close_time: closing.elapsed(), saw_the_end, yes })
}

pub fn yes_text(yes: Option<(Duration, u64)>) -> String {
    yes.map_or_else(|| "never".to_owned(), |(time, held)| format!("{}ms,peer_has={held}", time.as_millis()))
}

fn early_yes(yes: Option<(Duration, u64)>) -> Option<Finding> {
    yes.filter(|(_, held)| *held < WRITTEN as u64).map(|_| Finding::EarlyYes)
}

pub fn silent(recipe: u8, behaviour: Behaviour) -> io::Result<Vec<Finding>> {
    let pair = Pair::open(Some(LARGE_SEND_BUFFER))?;
    let addresses = pair.addresses()?;
    let accepted = write_all_eight(&pair.ours)?;
    let read = AtomicUsize::new(0);
    let closed = close_by_recipe(recipe, pair.ours, &pair.peer, behaviour, &read)?;
    thread::sleep(Duration::from_millis(500));
    let state_after = system::socket_state(addresses)?;
    let reading = connection::read_until_the_end(&pair.peer, READ_IDLE_LIMIT, &read)?;
    let reached = accepted == WRITTEN
        && closed.peer_held < WRITTEN as u64
        && closed.state_before.is_some()
        && closed.saw_the_end == (behaviour != Behaviour::NeverEnds);
    let closed_fully = state_after.is_none() && reading.end == "reset" && reading.bytes < WRITTEN;
    println!(
        "result case=silent recipe={recipe} peer={} precondition={} accepted={accepted} peer_held={} \
         on_our_side={} state_before_close={} peer_end_seen={} yes={} close_ms={} state_after_500ms={} \
         peer_read={} peer_end={} outcome={}",
        behaviour.name(),
        if reached { "reached" } else { "not-reached" },
        closed.peer_held,
        (accepted as u64).saturating_sub(closed.peer_held),
        closed.state_before.as_deref().unwrap_or("not-listed"),
        closed.saw_the_end,
        if recipe == 5 { yes_text(closed.yes) } else { "not-asked".to_owned() },
        closed.close_time.as_millis(),
        state_after.as_deref().unwrap_or("gone"),
        reading.bytes,
        reading.end,
        match (reached, closed_fully) {
            (false, _) => "undecided",
            (true, true) => "closed-fully",
            (true, false) => "not-closed-fully",
        },
    );
    let finding = Finding::Silent { recipe, behaviour, closed_fully: reached.then_some(closed_fully) };
    Ok([Some(finding), early_yes(closed.yes)].into_iter().flatten().collect())
}

pub fn honest(recipe: u8) -> io::Result<Vec<Finding>> {
    let pair = Pair::open(Some(LARGE_SEND_BUFFER))?;
    let accepted = write_all_eight(&pair.ours)?;
    let read = Arc::new(AtomicUsize::new(0));
    let held_at_first_step = system::bytes_received(&pair.peer, 0)?;
    let (reader_peer, reader_count) = (pair.peer.try_clone()?, Arc::clone(&read));
    let reader = thread::spawn(move || {
        thread::sleep(Duration::from_secs(2));
        connection::read_until_the_end(&reader_peer, READ_IDLE_LIMIT, &reader_count)
    });
    let closed = close_by_recipe(recipe, pair.ours, &pair.peer, Behaviour::NeverEnds, &read)?;
    let reading = reader.join().map_err(|_| io::Error::other("the reading peer panicked"))??;
    let reached = accepted == WRITTEN && held_at_first_step < WRITTEN as u64;
    let good = reading.bytes == WRITTEN && reading.end == "end";
    println!(
        "result case=honest recipe={recipe} precondition={} accepted={accepted} peer_held_at_first_step={held_at_first_step} \
         yes={} close_ms={} peer_read={} peer_end={} outcome={}",
        if reached { "reached" } else { "not-reached" },
        if recipe == 5 { yes_text(closed.yes) } else { "not-asked".to_owned() },
        closed.close_time.as_millis(),
        reading.bytes,
        reading.end,
        match (reached, good) {
            (false, _) => "undecided",
            (true, true) => "good",
            (true, false) => "not-good",
        },
    );
    let finding = Finding::Honest { recipe, good: reached.then_some(good) };
    Ok([Some(finding), early_yes(closed.yes)].into_iter().flatten().collect())
}
