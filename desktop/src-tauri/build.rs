use tauri_build::{AppManifest, Attributes};
use wdt_ipc_contract::IpcCommandNames;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let attributes = Attributes::new().app_manifest(AppManifest::new().commands(IpcCommandNames::WITH_HANDLER));
    tauri_build::try_build(attributes)?;
    Ok(())
}
