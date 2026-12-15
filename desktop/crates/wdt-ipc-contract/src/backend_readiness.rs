use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(tag = "type", rename_all = "camelCase", rename_all_fields = "camelCase")]
pub enum BackendReadiness {
    Starting,
    Ready,
    Failed { error_code: String },
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::BackendReadiness;

    #[test]
    fn every_variant_uses_the_type_discriminator() {
        assert_eq!(
            serde_json::to_value(BackendReadiness::Starting).unwrap(),
            json!({"type": "starting"})
        );
        assert_eq!(
            serde_json::to_value(BackendReadiness::Ready).unwrap(),
            json!({"type": "ready"})
        );
        assert_eq!(
            serde_json::to_value(BackendReadiness::Failed {
                error_code: "nodeStartFailed".to_owned()
            })
            .unwrap(),
            json!({"type": "failed", "errorCode": "nodeStartFailed"})
        );
    }

    #[test]
    fn failed_readiness_round_trips() {
        let failed = BackendReadiness::Failed {
            error_code: "diskFull".to_owned(),
        };

        let decoded: BackendReadiness = serde_json::from_value(serde_json::to_value(&failed).unwrap()).unwrap();

        assert_eq!(decoded, failed);
    }
}
