use std::cell::RefCell;

use gtk::prelude::*;
use webkit2gtk::WebView;

use crate::error::WindowChromeError;

const SECONDARY_BUTTON: u32 = 3;

thread_local! {
    static LAST_SECONDARY_PRESS: RefCell<Option<gdk::Event>> = const { RefCell::new(None) };
}

pub fn capture_secondary_presses(view: &WebView) {
    view.connect_button_press_event(|_view, event| {
        if event.button() == SECONDARY_BUTTON {
            let generic_event: gdk::Event = (**event).clone();
            LAST_SECONDARY_PRESS.with(|slot| *slot.borrow_mut() = Some(generic_event));
        }
        gtk::glib::Propagation::Proceed
    });
}

pub fn show_for_last_press(window: &gtk::ApplicationWindow) -> Result<bool, WindowChromeError> {
    let mut event = LAST_SECONDARY_PRESS
        .with(|slot| slot.borrow().clone())
        .ok_or_else(|| {
            WindowChromeError::NativeWindow("no secondary button press captured".into())
        })?;
    let toplevel = window
        .window()
        .ok_or_else(|| WindowChromeError::NativeWindow("the window has no GDK window".into()))?;
    Ok(toplevel.show_window_menu(&mut event))
}
