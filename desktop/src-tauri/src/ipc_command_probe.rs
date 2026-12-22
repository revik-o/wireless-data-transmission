use std::sync::Arc;

use serde_json::Value;
use tauri::ipc::{CallbackFn, InvokeBody};
use tauri::test::{MockRuntime, get_ipc_response, mock_builder, mock_context, noop_assets};
use tauri::webview::InvokeRequest;
use tauri::{WebviewUrl, WebviewWindow, WebviewWindowBuilder};

use crate::application_origin::PROTOCOL_ORIGIN_URL;
use crate::{ApplicationState, ManualMonotonicClock, StartupMarks};

pub(crate) fn application_with_window() -> (ApplicationState, tauri::App<MockRuntime>, WebviewWindow<MockRuntime>) {
    let clock = Arc::new(ManualMonotonicClock::starting_at(2_000_000_000));
    let state = ApplicationState::new(Arc::new(StartupMarks::in_memory(clock)));
    let application = state
        .install_into(mock_builder())
        .build(mock_context(noop_assets()))
        .unwrap();
    let window = WebviewWindowBuilder::new(&application, "main", WebviewUrl::default())
        .build()
        .unwrap();
    (state, application, window)
}

pub(crate) fn invoke(window: &WebviewWindow<MockRuntime>, command: &str, body: Value) -> Result<Value, Value> {
    get_ipc_response(
        window,
        InvokeRequest {
            cmd: command.to_owned(),
            callback: CallbackFn(0),
            error: CallbackFn(1),
            url: PROTOCOL_ORIGIN_URL.parse().unwrap(),
            body: InvokeBody::Json(body),
            headers: tauri::http::HeaderMap::default(),
            invoke_key: tauri::test::INVOKE_KEY.to_string(),
        },
    )
    .map(|response| response.deserialize::<Value>().unwrap())
}
