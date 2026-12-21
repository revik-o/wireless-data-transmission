#[derive(Debug, PartialEq, Eq)]
pub(crate) enum OwnerChange {
    Ignore,
    Appeared,
    Disappeared,
    Replaced,
}

pub(crate) fn classify_owner_change(
    tracked: Option<&str>,
    old_owner: Option<&str>,
    new_owner: Option<&str>,
) -> OwnerChange {
    if old_owner != tracked || new_owner == tracked {
        return OwnerChange::Ignore;
    }
    match (tracked, new_owner) {
        (None, Some(_)) => OwnerChange::Appeared,
        (Some(_), None) => OwnerChange::Disappeared,
        (Some(_), Some(_)) => OwnerChange::Replaced,
        (None, None) => OwnerChange::Ignore,
    }
}

pub(crate) fn snapshot_failure_is_harmless(announced: &str, current: Option<&str>) -> bool {
    current != Some(announced)
}

#[cfg(test)]
mod tests {
    use super::{OwnerChange, classify_owner_change, snapshot_failure_is_harmless};

    #[test]
    fn first_appearance_is_applied() {
        assert_eq!(
            classify_owner_change(None, None, Some(":1.5")),
            OwnerChange::Appeared
        );
    }

    #[test]
    fn duplicate_appearance_of_the_tracked_owner_is_ignored() {
        assert_eq!(
            classify_owner_change(Some(":1.5"), None, Some(":1.5")),
            OwnerChange::Ignore
        );
    }

    #[test]
    fn stale_disappearance_of_an_owner_that_is_not_tracked_is_ignored() {
        assert_eq!(
            classify_owner_change(None, Some(":1.5"), None),
            OwnerChange::Ignore
        );
        assert_eq!(
            classify_owner_change(Some(":1.6"), Some(":1.5"), None),
            OwnerChange::Ignore
        );
    }

    #[test]
    fn disappearance_of_the_tracked_owner_is_applied() {
        assert_eq!(
            classify_owner_change(Some(":1.5"), Some(":1.5"), None),
            OwnerChange::Disappeared
        );
    }

    #[test]
    fn handover_from_one_owner_to_another_is_a_replacement() {
        assert_eq!(
            classify_owner_change(Some(":1.5"), Some(":1.5"), Some(":1.6")),
            OwnerChange::Replaced
        );
    }

    #[test]
    fn change_without_any_owner_is_ignored() {
        assert_eq!(classify_owner_change(None, None, None), OwnerChange::Ignore);
    }

    #[test]
    fn snapshot_failure_is_harmless_when_the_owner_left() {
        assert!(snapshot_failure_is_harmless(":1.5", None));
    }

    #[test]
    fn snapshot_failure_is_harmless_when_the_owner_was_replaced() {
        assert!(snapshot_failure_is_harmless(":1.5", Some(":1.6")));
    }

    #[test]
    fn snapshot_failure_with_the_same_owner_still_present_is_a_real_failure() {
        assert!(!snapshot_failure_is_harmless(":1.5", Some(":1.5")));
    }
}
