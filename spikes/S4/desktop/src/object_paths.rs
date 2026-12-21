use zbus::OwnedObjectPath;

pub(crate) fn sorted(mut paths: Vec<OwnedObjectPath>) -> Vec<OwnedObjectPath> {
    paths.sort_by(|left, right| left.as_str().cmp(right.as_str()));
    paths
}

pub(crate) fn is_below(parent: &OwnedObjectPath, child: &OwnedObjectPath) -> bool {
    child
        .as_str()
        .strip_prefix(parent.as_str())
        .is_some_and(|remainder| remainder.starts_with('/'))
}

#[cfg(test)]
mod tests {
    use zbus::OwnedObjectPath;

    use super::{is_below, sorted};

    fn path(text: &str) -> OwnedObjectPath {
        OwnedObjectPath::try_from(text).expect("valid object path")
    }

    #[test]
    fn sorts_by_path_text() {
        assert_eq!(
            sorted(vec![path("/a/ag1"), path("/a/ag0")]),
            vec![path("/a/ag0"), path("/a/ag1")]
        );
    }

    #[test]
    fn a_path_is_below_its_parent_but_not_below_a_sibling_with_the_same_prefix() {
        assert!(is_below(&path("/a/ag0"), &path("/a/ag0/call0")));
        assert!(!is_below(&path("/a/ag1"), &path("/a/ag10/call0")));
        assert!(!is_below(&path("/a/ag0"), &path("/a/ag0")));
    }
}
