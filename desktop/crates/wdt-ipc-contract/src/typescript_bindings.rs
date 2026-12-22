use std::path::PathBuf;

use specta::Types;
use specta_typescript::{Exporter, Typescript};

use crate::{
    ApplicationInformation, BackendReadiness, CommandFailure, ContentSecurityPolicyViolationReport, ContractError,
    FirstContentfulPaintReport, FrontendStartupFailureReport, FrontendStartupMark, IpcNameConstants, SendFilesRequest,
    TransferProgressMessage, TransferState, TransferStateChanged, TransferSummary,
};

pub struct TypescriptBindings;

impl TypescriptBindings {
    pub const REGENERATE_COMMAND: &'static str = "cargo run -p wdt-ipc-contract --bin export-ipc-contract";

    pub fn committed_file_path() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../frontend/src/app/bridge/generated/ipc-contract.ts")
    }

    pub fn render() -> Result<String, ContractError> {
        let types = Types::default()
            .register::<ApplicationInformation>()
            .register::<BackendReadiness>()
            .register::<CommandFailure>()
            .register::<ContentSecurityPolicyViolationReport>()
            .register::<FirstContentfulPaintReport>()
            .register::<FrontendStartupFailureReport>()
            .register::<FrontendStartupMark>()
            .register::<SendFilesRequest>()
            .register::<TransferSummary>()
            .register::<TransferStateChanged>()
            .register::<TransferState>()
            .register::<TransferProgressMessage>();
        let exporter: Exporter = Typescript::default().into();
        let exported_types = exporter.framework_prelude("").export(&types, specta_serde::Format)?;
        Ok(format!("{exported_types}\n{}", IpcNameConstants::render()))
    }

    pub fn write_committed_file() -> Result<(), ContractError> {
        let path = Self::committed_file_path();
        if let Some(directory) = path.parent() {
            std::fs::create_dir_all(directory)?;
        }
        std::fs::write(path, Self::render()?)?;
        Ok(())
    }
}
