#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
#[path = "support/vector_mismatches.rs"]
mod vector_mismatches;

#[cfg(test)]
mod path_vectors {
    use crate::vector_loader::{read_cases, text_of};
    use crate::vector_mismatches::VectorMismatches;
    use wdt_protocol::{PathComponent, UncheckedRelativePath};

    #[test]
    fn every_path_without_an_existing_entry_gives_components_exactly_when_accepted() {
        let mut mismatches = VectorMismatches::default();
        let mut checked_cases = 0;
        for case in read_cases("paths/rules.json") {
            if case.get("existingEntries").is_some() {
                continue;
            }
            let text = text_of(&case, "relativePath");
            let components = UncheckedRelativePath::new(text.to_owned()).path_components();
            let joined = components.map(|components| {
                components
                    .iter()
                    .map(PathComponent::as_text)
                    .collect::<Vec<_>>()
                    .join("/")
            });
            let expected = (text_of(&case, "expected") == "accepted").then(|| text.to_owned());
            mismatches.compare(text_of(&case, "name"), &expected, &joined);
            checked_cases += 1;
        }
        mismatches.assert_none();
        assert_eq!(checked_cases, 27);
    }
}
