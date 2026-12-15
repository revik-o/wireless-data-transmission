use std::sync::Arc;

use tauri::State;
use wdt_ipc_contract::{BackendReadiness, CommandFailure};

use crate::BackendReadinessState;

#[tauri::command]
pub async fn get_backend_readiness(
    readiness: State<'_, Arc<BackendReadinessState>>,
) -> Result<BackendReadiness, CommandFailure> {
    Ok(readiness.current())
}
