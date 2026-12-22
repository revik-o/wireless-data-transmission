use crate::{IpcCommandNames, IpcEventNames, ProvisionalIpcName};

pub struct ProvisionalIpcNames;

impl ProvisionalIpcNames {
    pub const COMMANDS_WITHOUT_HANDLER: &'static [ProvisionalIpcName] =
        &[ProvisionalIpcName::new(IpcCommandNames::SEND_FILES, "WP-3.2")];

    pub const COMMANDS_WITHOUT_FRONTEND_CALLER: &'static [ProvisionalIpcName] = &[ProvisionalIpcName::new(
        IpcCommandNames::GET_APPLICATION_INFORMATION,
        "WP-3.1",
    )];

    pub const EVENTS_WITHOUT_EMITTER: &'static [ProvisionalIpcName] =
        &[ProvisionalIpcName::new(IpcEventNames::TRANSFER_STATE_CHANGED, "WP-3.2")];
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeSet;

    use super::ProvisionalIpcNames;
    use crate::{IpcCommandNames, IpcEventNames};

    fn names_of(provisional_names: &[crate::ProvisionalIpcName]) -> BTreeSet<&'static str> {
        provisional_names.iter().map(crate::ProvisionalIpcName::name).collect()
    }

    #[test]
    fn a_command_without_a_handler_is_not_also_listed_as_having_one() {
        let with_handler: BTreeSet<&str> = IpcCommandNames::WITH_HANDLER.iter().copied().collect();

        assert!(names_of(ProvisionalIpcNames::COMMANDS_WITHOUT_HANDLER).is_disjoint(&with_handler));
    }

    #[test]
    fn a_command_without_a_frontend_caller_has_a_handler() {
        let with_handler: BTreeSet<&str> = IpcCommandNames::WITH_HANDLER.iter().copied().collect();

        assert!(names_of(ProvisionalIpcNames::COMMANDS_WITHOUT_FRONTEND_CALLER).is_subset(&with_handler));
    }

    #[test]
    fn an_event_without_an_emitter_is_not_also_listed_as_having_one() {
        let with_emitter: BTreeSet<&str> = IpcEventNames::WITH_EMITTER.iter().copied().collect();

        assert!(names_of(ProvisionalIpcNames::EVENTS_WITHOUT_EMITTER).is_disjoint(&with_emitter));
    }

    #[test]
    fn every_provisional_name_names_its_owning_work_package() {
        let every_provisional_name = ProvisionalIpcNames::COMMANDS_WITHOUT_HANDLER
            .iter()
            .chain(ProvisionalIpcNames::COMMANDS_WITHOUT_FRONTEND_CALLER)
            .chain(ProvisionalIpcNames::EVENTS_WITHOUT_EMITTER);

        for provisional_name in every_provisional_name {
            assert!(
                provisional_name.owning_work_package().starts_with("WP-"),
                "{} has no owning work package",
                provisional_name.name()
            );
        }
    }

    #[test]
    fn no_name_is_declared_twice() {
        let commands = IpcCommandNames::all();
        let events = IpcEventNames::all();

        assert_eq!(commands.len(), commands.iter().collect::<BTreeSet<_>>().len());
        assert_eq!(events.len(), events.iter().collect::<BTreeSet<_>>().len());
    }
}
