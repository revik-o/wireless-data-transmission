use crate::{ProvisionalIpcName, ProvisionalIpcNames};

pub struct IpcEventNames;

impl IpcEventNames {
    pub const BACKEND_READINESS_CHANGED: &'static str = "backend-readiness-changed";
    pub const TRANSFER_STATE_CHANGED: &'static str = "transfer-state-changed";

    pub const WITH_EMITTER: &'static [&'static str] = &[Self::BACKEND_READINESS_CHANGED];

    pub fn all() -> Vec<&'static str> {
        Self::WITH_EMITTER
            .iter()
            .copied()
            .chain(
                ProvisionalIpcNames::EVENTS_WITHOUT_EMITTER
                    .iter()
                    .map(ProvisionalIpcName::name),
            )
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::IpcEventNames;

    #[test]
    fn every_declared_name_is_reachable_from_all() {
        let declared_names: Vec<&str> = include_str!("ipc_event_names.rs")
            .lines()
            .filter(|line| line.trim_start().starts_with("pub const "))
            .filter_map(|line| line.split('"').nth(1))
            .collect();
        let reachable_names = IpcEventNames::all();

        assert_eq!(declared_names.len(), reachable_names.len());
        for declared_name in declared_names {
            assert!(
                reachable_names.contains(&declared_name),
                "{declared_name} is in neither the handled list nor a provisional list"
            );
        }
    }
}
