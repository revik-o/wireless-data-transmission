#[path = "src/ipc_command_names.rs"]
mod ipc_command_names;

use ipc_command_names::IpcCommandNames;
use tauri_build::{AppManifest, Attributes};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let attributes = Attributes::new().app_manifest(AppManifest::new().commands(IpcCommandNames::ALL));
    tauri_build::try_build(attributes)?;
    Ok(())
}
