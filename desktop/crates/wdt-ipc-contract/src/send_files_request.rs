use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct SendFilesRequest {
    peer_fingerprint: String,
    file_paths: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    display_title: Option<String>,
}

impl SendFilesRequest {
    pub fn peer_fingerprint(&self) -> &str {
        &self.peer_fingerprint
    }

    pub fn file_paths(&self) -> &[String] {
        &self.file_paths
    }

    pub fn display_title(&self) -> Option<&str> {
        self.display_title.as_deref()
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::SendFilesRequest;

    #[test]
    fn serializes_with_camel_case_names_and_omits_an_absent_title() {
        let request = SendFilesRequest::builder()
            .peer_fingerprint("ab12".to_owned())
            .file_paths(vec!["/home/user/report.pdf".to_owned()])
            .build();

        let encoded = serde_json::to_value(&request).unwrap();

        assert_eq!(
            encoded,
            json!({"peerFingerprint": "ab12", "filePaths": ["/home/user/report.pdf"]})
        );
    }

    #[test]
    fn deserializes_a_request_without_a_title() {
        let request: SendFilesRequest =
            serde_json::from_value(json!({"peerFingerprint": "ab12", "filePaths": []})).unwrap();

        assert_eq!(request.display_title(), None);
        assert_eq!(request.peer_fingerprint(), "ab12");
        assert_eq!(request.file_paths(), [] as [String; 0]);
    }
}
