use crate::{ProvisionalIpcName, ProvisionalIpcNames};

pub struct IpcCommandNames;

impl IpcCommandNames {
    pub const GET_APPLICATION_INFORMATION: &'static str = "get_application_information";
    pub const GET_BACKEND_READINESS: &'static str = "get_backend_readiness";
    pub const WATCH_TRANSFER_PROGRESS: &'static str = "watch_transfer_progress";
    pub const REPORT_FRONTEND_STARTUP_MARK: &'static str = "report_frontend_startup_mark";
    pub const REPORT_FIRST_CONTENTFUL_PAINT: &'static str = "report_first_contentful_paint";
    pub const REPORT_CONTENT_SECURITY_POLICY_VIOLATION: &'static str = "report_content_security_policy_violation";
    pub const REPORT_FRONTEND_STARTUP_FAILURE: &'static str = "report_frontend_startup_failure";
    pub const SEND_FILES: &'static str = "send_files";

    pub const WITH_HANDLER: &'static [&'static str] = &[
        Self::GET_APPLICATION_INFORMATION,
        Self::GET_BACKEND_READINESS,
        Self::WATCH_TRANSFER_PROGRESS,
        Self::REPORT_FRONTEND_STARTUP_MARK,
        Self::REPORT_FIRST_CONTENTFUL_PAINT,
        Self::REPORT_CONTENT_SECURITY_POLICY_VIOLATION,
        Self::REPORT_FRONTEND_STARTUP_FAILURE,
    ];

    pub fn all() -> Vec<&'static str> {
        Self::WITH_HANDLER
            .iter()
            .copied()
            .chain(
                ProvisionalIpcNames::COMMANDS_WITHOUT_HANDLER
                    .iter()
                    .map(ProvisionalIpcName::name),
            )
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::IpcCommandNames;

    #[test]
    fn every_declared_name_is_reachable_from_all() {
        let declared_names: Vec<&str> = include_str!("ipc_command_names.rs")
            .lines()
            .filter(|line| line.trim_start().starts_with("pub const "))
            .filter_map(|line| line.split('"').nth(1))
            .collect();
        let reachable_names = IpcCommandNames::all();

        assert_eq!(declared_names.len(), reachable_names.len());
        for declared_name in declared_names {
            assert!(
                reachable_names.contains(&declared_name),
                "{declared_name} is in neither the handled list nor a provisional list"
            );
        }
    }
}
