mod abortable_sink;
mod connection_intent;
mod connection_limits;
mod duplicate_session_rule;
mod established_handshake;
mod frame_reader;
mod frame_writer;
mod graceful_close;
mod handshake_channel;
mod handshake_deadlines;
mod handshake_failure_kind;
mod initiator_handshake;
mod local_address_gate;
mod local_trust_view;
mod message_family;
mod preamble;
mod process_hardening;
mod record_codec;
mod responder_handshake;
mod responder_trust_check;
mod session_activity;
mod session_connection;
mod session_connector;
mod session_error;
mod session_guard;
mod session_inbound;
mod session_listener;
mod session_phase;
mod session_phase_changed;
mod session_phase_tracker;
mod session_reader;
mod session_writer;
mod tcp_socket_options;
mod transport_failure;

#[cfg(target_os = "linux")]
mod linux_process_hardening;
#[cfg(target_os = "windows")]
mod windows_process_hardening;

#[cfg(test)]
mod conformance_tests;
#[cfg(test)]
mod loopback_tests;
#[cfg(test)]
mod test_support;

pub use connection_intent::{ConnectionIntent, ConnectionPurpose, StreamIndex};
pub use connection_limits::ConnectionLimits;
pub use duplicate_session_rule::{DuplicateOutcome, DuplicateSessionRule};
pub use handshake_failure_kind::HandshakeFailureKind;
pub use initiator_handshake::ExpectedPeer;
pub use local_address_gate::{AddressCheck, LocalAddressGate};
pub use local_trust_view::{LocalTrustView, PeerStanding, TrustRevocation};
pub use process_hardening::ProcessHardening;
pub use session_activity::SessionActivity;
pub use session_connection::SessionConnection;
pub use session_connector::SessionConnector;
pub use session_error::SessionError;
pub use session_inbound::{SessionEndReason, SessionInbound};
pub use session_listener::{RunningSessionListener, SessionListener};
pub use session_phase::SessionPhase;
pub use session_phase_changed::SessionPhaseChanged;
pub use session_phase_tracker::SessionPhaseTracker;
pub use transport_failure::TransportFailure;

pub(crate) use abortable_sink::AbortableSink;
pub(crate) use connection_limits::UnknownSessionPermit;
pub(crate) use established_handshake::EstablishedHandshake;
pub(crate) use frame_reader::{FrameFailure, FrameReader};
pub(crate) use frame_writer::FrameWriter;
pub(crate) use graceful_close::GracefulClose;
pub(crate) use handshake_channel::{HandshakeChannel, HandshakeMessage};
pub(crate) use handshake_deadlines::HandshakeDeadlines;
pub(crate) use initiator_handshake::InitiatorHandshake;
pub(crate) use message_family::{MessageFamily, MessageTransferIdentifier};
pub(crate) use preamble::Preamble;
pub(crate) use record_codec::RecordCodec;
pub(crate) use responder_handshake::ResponderHandshake;
pub(crate) use responder_trust_check::{ResponderTrustCheck, SessionScope};
pub(crate) use session_guard::{Admission, SessionGuard};
pub(crate) use session_reader::SessionReader;
pub(crate) use session_writer::{SessionWriter, WriterCommand};
pub(crate) use tcp_socket_options::TcpSocketOptions;
