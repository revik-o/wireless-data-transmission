use std::io;
use std::sync::mpsc::{Receiver, RecvTimeoutError, channel};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use crate::verdict::Finding;

type Outcome = io::Result<Vec<Finding>>;

pub struct Running {
    name: String,
    due: Instant,
    receiver: Receiver<Outcome>,
    thread: JoinHandle<()>,
}

pub struct Runner {
    deadline: Instant,
    plants: Vec<String>,
    pub findings: Vec<Finding>,
    pub unmeasured: Vec<String>,
}

impl Runner {
    pub fn new(whole_run_limit: Duration, plants: Vec<String>) -> Self {
        Runner { deadline: Instant::now() + whole_run_limit, plants, findings: Vec::new(), unmeasured: Vec::new() }
    }

    pub fn start(&self, name: &str, limit: Duration, work: impl FnOnce() -> Outcome + Send + 'static) -> Running {
        let (sender, receiver) = channel();
        let planted = self
            .plants
            .iter()
            .find_map(|plant| plant.split_once(':').filter(|(_, case)| *case == name).map(|(kind, _)| kind.to_owned()));
        let thread = thread::spawn(move || {
            let outcome = match planted.as_deref() {
                Some("hang") => loop {
                    thread::park();
                },
                Some("panic") => panic!("planted panic"),
                Some(_) => Err(io::Error::other("planted error")),
                None => work(),
            };
            let _ = sender.send(outcome);
        });
        Running { name: name.to_owned(), due: (Instant::now() + limit).min(self.deadline), receiver, thread }
    }

    pub fn finish(&mut self, running: Running) {
        let allowed = running.due.saturating_duration_since(Instant::now());
        let reason = match running.receiver.recv_timeout(allowed) {
            Ok(Ok(findings)) => return self.findings.extend(findings),
            Ok(Err(error)) => format!("error: {error}"),
            Err(RecvTimeoutError::Timeout) => "hung: no result within its time limit".to_owned(),
            Err(RecvTimeoutError::Disconnected) => {
                let _ = running.thread.join();
                "panicked, the message is in the error output".to_owned()
            }
        };
        println!("result case={} outcome=not-measured reason=\"{reason}\"", running.name);
        self.unmeasured.push(running.name);
    }
}
