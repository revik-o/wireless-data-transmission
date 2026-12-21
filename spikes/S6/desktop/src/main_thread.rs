use tauri::WebviewWindow;

use crate::error::WindowChromeError;

pub fn run_on_main_thread<Output, Work>(
    window: &WebviewWindow,
    work: Work,
) -> Result<Output, WindowChromeError>
where
    Output: Send + 'static,
    Work: FnOnce(&WebviewWindow) -> Result<Output, WindowChromeError> + Send + 'static,
{
    let (sender, receiver) = std::sync::mpsc::channel();
    let window_for_main_thread = window.clone();
    window
        .run_on_main_thread(move || {
            let _ = sender.send(work(&window_for_main_thread));
        })
        .map_err(|failure| WindowChromeError::NativeWindow(failure.to_string()))?;
    receiver
        .recv()
        .map_err(|failure| WindowChromeError::NativeWindow(failure.to_string()))?
}
