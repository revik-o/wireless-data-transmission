#![forbid(unsafe_code)]

pub mod call_state;
pub mod client;
pub mod error;
pub mod event;
pub mod introspection;
pub mod mock;
pub mod names;

mod object_paths;
mod observation;
mod owner_decision;
mod proxy;
mod service_owner;
mod tracker;
mod watcher;

pub use call_state::CallState;
pub use client::TelephonyClient;
pub use error::TelephonyError;
pub use event::{CallSnapshot, TelephonyEvent};
