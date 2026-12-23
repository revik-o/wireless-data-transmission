#[cfg(all(dev, not(debug_assertions)))]
compile_error!(
    "a release build must come from `cargo tauri build`; a plain `cargo build --release` produces a development-mode binary that loads the development server"
);

mod application_error;
pub(crate) mod application_information_command;
mod application_origin;
mod application_runner;
mod application_settings;
mod application_state;
pub(crate) mod backend_readiness_command;
mod backend_readiness_state;
mod canvas_color;
mod debug_startup_hooks;
mod dialog_startup_stall_presenter;
mod display_language;
mod frontend_report;
mod frontend_report_state;
pub(crate) mod frontend_startup_report_commands;
#[cfg(test)]
mod ipc_command_probe;
#[cfg(test)]
mod ipc_contract_coverage;
mod language_preference;
mod launch_arguments;
mod link_refusing_open_options;
#[cfg(target_os = "linux")]
mod link_refusing_open_options_linux;
#[cfg(target_os = "windows")]
mod link_refusing_open_options_windows;
mod logging;
#[cfg(test)]
mod main_window_capability;
mod main_window_factory;
#[cfg(test)]
mod manual_monotonic_clock;
mod monitor_bounds;
mod monitor_listing;
mod monotonic_clock;
mod navigation_policy;
mod node_start_behavior;
mod node_startup;
mod product_name;
mod regular_file_opening;
mod second_launch_handler;
mod settings_file;
mod stand_in_node;
mod stand_in_transfer_progress;
mod startup_hardening;
mod startup_mark;
mod startup_marks;
mod startup_sequence;
mod startup_stall;
mod startup_stall_choice;
mod startup_stall_presenter;
mod startup_stall_text;
mod startup_supervision_outcome;
mod startup_supervisor;
mod startup_trace_entry;
mod startup_trace_file;
mod startup_watchdog;
pub(crate) mod transfer_progress_command;
mod visible_window_position;
mod window_geometry;
mod window_geometry_saver;
mod window_position;
mod window_reveal;
mod window_reveal_trigger;
#[cfg(test)]
mod windows_symbolic_link;

pub use application_error::ApplicationError;
pub use application_runner::ApplicationRunner;

pub(crate) use application_origin::ApplicationOrigin;
pub(crate) use application_settings::ApplicationSettings;
pub(crate) use application_state::ApplicationState;
pub(crate) use backend_readiness_state::BackendReadinessState;
pub(crate) use canvas_color::CanvasColor;
pub(crate) use debug_startup_hooks::DebugStartupHooks;
pub(crate) use dialog_startup_stall_presenter::DialogStartupStallPresenter;
pub(crate) use display_language::DisplayLanguage;
pub(crate) use frontend_report::FrontendReport;
pub(crate) use frontend_report_state::FrontendReportState;
pub(crate) use language_preference::LanguagePreference;
pub(crate) use launch_arguments::LaunchArguments;
pub(crate) use link_refusing_open_options::LinkRefusingOpenOptions;
pub(crate) use logging::Logging;
pub(crate) use main_window_factory::MainWindowFactory;
#[cfg(test)]
pub(crate) use manual_monotonic_clock::ManualMonotonicClock;
pub(crate) use monitor_bounds::MonitorBounds;
pub(crate) use monitor_listing::MonitorListing;
pub(crate) use monotonic_clock::MonotonicClock;
pub(crate) use navigation_policy::NavigationPolicy;
pub(crate) use node_start_behavior::NodeStartBehavior;
pub(crate) use node_startup::NodeStartup;
pub(crate) use product_name::ProductName;
pub(crate) use regular_file_opening::RegularFileOpening;
pub(crate) use second_launch_handler::handle_second_launch;
pub(crate) use settings_file::SettingsFile;
pub(crate) use stand_in_node::StandInNode;
pub(crate) use stand_in_transfer_progress::StandInTransferProgress;
pub(crate) use startup_hardening::StartupHardening;
pub(crate) use startup_mark::StartupMark;
pub(crate) use startup_marks::StartupMarks;
pub(crate) use startup_sequence::StartupSequence;
pub(crate) use startup_stall::StartupStall;
pub(crate) use startup_stall_choice::StartupStallChoice;
pub(crate) use startup_stall_presenter::StartupStallPresenter;
pub(crate) use startup_stall_text::StartupStallText;
pub(crate) use startup_supervision_outcome::StartupSupervisionOutcome;
pub(crate) use startup_supervisor::StartupSupervisor;
pub(crate) use startup_trace_entry::StartupTraceEntry;
pub(crate) use startup_trace_file::StartupTraceFile;
pub(crate) use startup_watchdog::StartupWatchdog;
pub(crate) use visible_window_position::VisibleWindowPosition;
pub(crate) use window_geometry::WindowGeometry;
pub(crate) use window_geometry_saver::WindowGeometrySaver;
pub(crate) use window_position::WindowPosition;
pub(crate) use window_reveal::WindowReveal;
pub(crate) use window_reveal_trigger::WindowRevealTrigger;
#[cfg(all(test, windows))]
pub(crate) use windows_symbolic_link::WindowsSymbolicLink;
