mod abortable_sink;
mod abortable_source;
mod close_signal;
mod closing_stranger;
mod code_exchange_progress;
mod connection_intent;
mod connection_limits;
mod duplicate_key;
mod duplicate_session_rule;
mod established_handshake;
mod frame_reader;
mod frame_writer;
mod graceful_close;
mod handshake_channel;
mod handshake_deadlines;
mod handshake_failure_kind;
mod incoming_connection;
mod initiator_handshake;
mod interface_source;
mod listener_address_selection;
mod listening_socket;
mod local_address_gate;
mod local_trust_view;
mod message_direction;
mod message_family;
mod network_interface;
#[cfg(test)]
mod observed_transport;
mod pairing_admission;
mod preamble;
mod process_hardening;
mod record_codec;
mod record_withdrawal;
mod responder_handshake;
mod responder_trust_check;
mod send_acknowledgement;
mod session_activity;
mod session_binding;
mod session_close_reason;
mod session_closed_trace;
mod session_connection;
mod session_connector;
mod session_context;
mod session_displacement;
mod session_error;
mod session_guard;
mod session_inbound;
mod session_inbound_stream;
mod session_listener;
mod session_phase;
mod session_phase_changed;
mod session_phase_tracker;
mod session_reader;
mod session_registry;
mod session_standing;
mod session_supervisor;
mod session_writer;
mod tcp_sink;
mod tcp_socket_options;
mod transport_failure;
mod trust_observation;

#[cfg(target_os = "linux")]
mod linux_listening_socket;
#[cfg(target_os = "linux")]
mod linux_process_hardening;
#[cfg(target_os = "linux")]
mod linux_send_acknowledgement;
#[cfg(target_os = "windows")]
mod windows_listening_socket;
#[cfg(target_os = "windows")]
mod windows_process_hardening;
#[cfg(target_os = "windows")]
mod windows_send_acknowledgement;

#[cfg(test)]
mod admission_tests;
#[cfg(test)]
mod blocked_delivery_tests;
#[cfg(test)]
mod closing_tests;
#[cfg(test)]
mod code_exchange_tests;
#[cfg(test)]
mod conformance_tests;
#[cfg(test)]
mod loopback_tests;
#[cfg(test)]
mod pairing_request_tests;
#[cfg(test)]
mod reset_over_tcp_tests;
#[cfg(test)]
mod revocation_tests;
#[cfg(test)]
mod sending_tests;
#[cfg(test)]
mod session_end_tests;
#[cfg(test)]
mod session_harness;
#[cfg(test)]
mod stranger_end_tests;
#[cfg(test)]
mod stranger_place_tests;
#[cfg(test)]
mod stranger_reset_tests;
#[cfg(test)]
mod stranger_tests;
#[cfg(test)]
mod test_support;

pub use connection_intent::{ConnectionIntent, ConnectionPurpose, StreamIndex};
pub use connection_limits::ConnectionLimits;
pub use duplicate_session_rule::{DuplicateOutcome, DuplicateSessionRule};
pub use handshake_failure_kind::HandshakeFailureKind;
pub use initiator_handshake::ExpectedPeer;
pub use interface_source::InterfaceSource;
pub use listener_address_selection::ListenerAddressSelection;
pub use local_trust_view::{LocalTrustView, PeerStanding, TrustRevocation};
pub use network_interface::NetworkInterface;
pub use pairing_admission::PairingAdmission;
pub use process_hardening::ProcessHardening;
pub use session_activity::SessionActivity;
pub use session_close_reason::SessionCloseReason;
pub use session_closed_trace::SessionClosedTrace;
pub use session_connection::SessionConnection;
pub use session_connector::SessionConnector;
pub use session_context::SessionContext;
pub use session_error::SessionError;
pub use session_inbound::{SessionEndReason, SessionInbound};
pub use session_inbound_stream::SessionInboundStream;
pub use session_listener::{RunningSessionListener, SessionListener};
pub use session_phase::SessionPhase;
pub use session_phase_changed::SessionPhaseChanged;
pub use session_phase_tracker::SessionPhaseTracker;
pub use session_registry::SessionRegistry;
pub use transport_failure::TransportFailure;

pub(crate) use abortable_sink::AbortableSink;
pub(crate) use abortable_source::AbortableSource;
pub(crate) use close_signal::{CloseMode, CloseSignal};
pub(crate) use closing_stranger::ClosingStranger;
pub(crate) use code_exchange_progress::CodeExchangeProgress;
pub(crate) use connection_limits::{AdmissionPermit, ClosingPlace, PendingHandshakePermit};
pub(crate) use duplicate_key::DuplicateKey;
pub(crate) use established_handshake::EstablishedHandshake;
pub(crate) use frame_reader::{FrameFailure, FrameReader};
pub(crate) use frame_writer::FrameWriter;
pub(crate) use graceful_close::GracefulClose;
pub(crate) use handshake_channel::{HandshakeChannel, HandshakeMessage};
pub(crate) use handshake_deadlines::{HandshakeDeadlines, HandshakeTimeouts};
pub(crate) use incoming_connection::IncomingConnection;
pub(crate) use initiator_handshake::InitiatorHandshake;
pub(crate) use listening_socket::ListeningSocket;
pub(crate) use local_address_gate::LocalAddressGate;
pub(crate) use message_direction::MessageDirection;
pub(crate) use message_family::{MessageFamily, MessageTransferIdentifier};
pub(crate) use preamble::Preamble;
pub(crate) use record_codec::RecordCodec;
pub(crate) use record_withdrawal::RecordWithdrawal;
pub(crate) use responder_handshake::ResponderHandshake;
pub(crate) use responder_trust_check::{ResponderTrustCheck, SessionScope};
pub(crate) use session_binding::{Binding, PairingResultDirection, SessionBinding};
pub(crate) use session_displacement::SessionDisplacement;
pub(crate) use session_guard::{Admission, SessionGuard};
pub(crate) use session_reader::SessionReader;
pub(crate) use session_registry::{DisplacementSignal, SessionRegistration};
pub(crate) use session_standing::SessionStanding;
pub(crate) use session_supervisor::SessionSupervisor;
pub(crate) use session_writer::{SessionWriter, WriterEnd};
pub(crate) use tcp_socket_options::TcpSocketOptions;
pub(crate) use trust_observation::TrustObservation;
