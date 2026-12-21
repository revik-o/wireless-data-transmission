use serde::Serialize;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct ClipboardObservation {
    backend: String,
    selection: String,
    target_names: Vec<String>,
    text: Option<String>,
    uri_list: Vec<String>,
    is_marked_secret: bool,
}

impl ClipboardObservation {
    pub fn target_names(&self) -> &[String] {
        &self.target_names
    }

    pub fn text(&self) -> Option<&str> {
        self.text.as_deref()
    }

    pub fn uri_list(&self) -> &[String] {
        &self.uri_list
    }

    pub fn is_marked_secret(&self) -> bool {
        self.is_marked_secret
    }
}

#[cfg(test)]
mod tests {
    use super::ClipboardObservation;

    #[test]
    fn serializes_with_camel_case_field_names() {
        let observation = ClipboardObservation::builder()
            .backend("x11".to_owned())
            .selection("CLIPBOARD".to_owned())
            .target_names(vec!["TARGETS".to_owned()])
            .uri_list(vec![])
            .is_marked_secret(false)
            .build();

        let json = serde_json::to_string(&observation).unwrap();

        assert_eq!(
            json,
            "{\"backend\":\"x11\",\"selection\":\"CLIPBOARD\",\"targetNames\":[\"TARGETS\"],\"text\":null,\"uriList\":[],\"isMarkedSecret\":false}"
        );
    }
}
