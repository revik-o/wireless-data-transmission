use serde::{Deserialize, Serialize};

use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum WifiBand {
    #[serde(rename = "2.4GHz")]
    TwoPointFourGigahertz,
    #[serde(rename = "5GHz")]
    FiveGigahertz,
    #[serde(rename = "6GHz")]
    SixGigahertz,
}

wire_string!(WifiBand);
