use crate::{IpcCommandNames, IpcEventNames};

pub struct IpcNameConstants;

impl IpcNameConstants {
    pub fn render() -> String {
        format!(
            "{}\n{}",
            Self::render_object("ipcCommandNames", &IpcCommandNames::all(), '_'),
            Self::render_object("ipcEventNames", &IpcEventNames::all(), '-'),
        )
    }

    fn camel_case_key(name: &str, separator: char) -> String {
        let mut key = String::new();
        let mut capitalize_next = false;
        for character in name.chars() {
            if character == separator {
                capitalize_next = true;
            } else if capitalize_next {
                key.extend(character.to_uppercase());
                capitalize_next = false;
            } else {
                key.push(character);
            }
        }
        key
    }

    fn render_member(name: &str, separator: char) -> String {
        format!("\t{}: \"{name}\",\n", Self::camel_case_key(name, separator))
    }

    fn render_object(object_name: &str, names: &[&str], separator: char) -> String {
        let mut sorted_names = names.to_vec();
        sorted_names.sort_unstable();
        let members: String = sorted_names
            .iter()
            .map(|name| Self::render_member(name, separator))
            .collect();
        format!("export const {object_name} = {{\n{members}}} as const;\n")
    }
}

#[cfg(test)]
mod tests {
    use super::IpcNameConstants;

    #[test]
    fn snake_case_names_become_camel_case_keys() {
        assert_eq!(
            IpcNameConstants::camel_case_key("report_first_contentful_paint", '_'),
            "reportFirstContentfulPaint"
        );
    }

    #[test]
    fn kebab_case_names_become_camel_case_keys() {
        assert_eq!(
            IpcNameConstants::camel_case_key("backend-readiness-changed", '-'),
            "backendReadinessChanged"
        );
    }

    #[test]
    fn the_rendering_declares_both_objects_as_constants() {
        let rendered = IpcNameConstants::render();

        assert!(rendered.contains("export const ipcCommandNames = {"));
        assert!(rendered.contains("\tsendFiles: \"send_files\","));
        assert!(rendered.contains("export const ipcEventNames = {"));
        assert!(rendered.contains("\ttransferStateChanged: \"transfer-state-changed\","));
    }
}
