use std::ffi::c_void;
use std::ptr::{null, null_mut};

use windows_sys::Wdk::System::SystemServices::RtlGetVersion;
use windows_sys::Win32::Foundation::{LPARAM, POINT, RECT, WPARAM};
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::System::SystemInformation::OSVERSIONINFOW;
use windows_sys::Win32::UI::HiDpi::GetDpiForWindow;
use windows_sys::Win32::UI::Input::KeyboardAndMouse::{
    TME_LEAVE, TME_NONCLIENT, TRACKMOUSEEVENT, TrackMouseEvent,
};
use windows_sys::Win32::UI::Shell::{
    DefSubclassProc, RemoveWindowSubclass, SUBCLASSPROC, SetWindowSubclass,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DestroyWindow, EnableMenuItem, GWL_STYLE, GetCursorPos, GetSystemMenu,
    GetWindowLongW, GetWindowRect, HWND_TOP, IsIconic, IsZoomed, MF_BYCOMMAND, MF_ENABLED,
    MF_GRAYED, PostMessageW, SC_MAXIMIZE, SC_MINIMIZE, SC_MOVE, SC_RESTORE, SC_SIZE,
    SWP_HIDEWINDOW, SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER, SWP_SHOWWINDOW,
    SendMessageW, SetForegroundWindow, SetWindowPos, TPM_LEFTBUTTON, TPM_RETURNCMD,
    TrackPopupMenuEx, WM_SYSCOMMAND, WS_CHILD, WS_THICKFRAME, WS_VISIBLE,
};

use crate::error::WindowChromeError;
use crate::geometry::PhysicalRectangle;
use crate::menu_placement::MenuPlacement;
use crate::system_menu::SystemMenuItemStates;

pub type WindowHandle = *mut c_void;

fn null_terminated_utf16(text: &str) -> Vec<u16> {
    text.encode_utf16().chain(std::iter::once(0)).collect()
}

fn failed(call: &str) -> WindowChromeError {
    WindowChromeError::NativeWindow(format!("{call} failed"))
}

#[expect(unsafe_code)]
pub fn build_number() -> u32 {
    let mut version = OSVERSIONINFOW {
        dwOSVersionInfoSize: size_of::<OSVERSIONINFOW>() as u32,
        dwMajorVersion: 0,
        dwMinorVersion: 0,
        dwBuildNumber: 0,
        dwPlatformId: 0,
        szCSDVersion: [0; 128],
    };
    let status = unsafe { RtlGetVersion(&mut version) };
    if status == 0 {
        version.dwBuildNumber
    } else {
        0
    }
}

#[expect(unsafe_code)]
pub fn dots_per_inch(window: WindowHandle) -> u32 {
    unsafe { GetDpiForWindow(window) }
}

#[expect(unsafe_code)]
fn module_handle() -> *mut c_void {
    unsafe { GetModuleHandleW(null()) }
}

#[expect(unsafe_code)]
pub fn create_child_overlay(
    parent: WindowHandle,
    bounds: PhysicalRectangle,
) -> Result<WindowHandle, WindowChromeError> {
    let class_name = null_terminated_utf16("STATIC");
    let overlay = unsafe {
        CreateWindowExW(
            0,
            class_name.as_ptr(),
            null(),
            WS_CHILD | WS_VISIBLE,
            bounds.left,
            bounds.top,
            bounds.width,
            bounds.height,
            parent,
            null_mut(),
            module_handle(),
            null(),
        )
    };
    if overlay.is_null() {
        Err(failed("CreateWindowExW"))
    } else {
        Ok(overlay)
    }
}

#[expect(unsafe_code)]
pub fn destroy_window(window: WindowHandle) {
    unsafe {
        DestroyWindow(window);
    }
}

#[expect(unsafe_code)]
pub fn place_on_top(
    window: WindowHandle,
    bounds: PhysicalRectangle,
) -> Result<(), WindowChromeError> {
    let succeeded = unsafe {
        SetWindowPos(
            window,
            HWND_TOP,
            bounds.left,
            bounds.top,
            bounds.width,
            bounds.height,
            SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
    };
    if succeeded == 0 {
        Err(failed("SetWindowPos"))
    } else {
        Ok(())
    }
}

#[expect(unsafe_code)]
pub fn install_subclass(
    window: WindowHandle,
    procedure: SUBCLASSPROC,
    identifier: usize,
    reference_data: usize,
) -> Result<(), WindowChromeError> {
    let succeeded = unsafe { SetWindowSubclass(window, procedure, identifier, reference_data) };
    if succeeded == 0 {
        Err(failed("SetWindowSubclass"))
    } else {
        Ok(())
    }
}

#[expect(unsafe_code)]
pub fn remove_subclass(window: WindowHandle, procedure: SUBCLASSPROC, identifier: usize) {
    unsafe {
        RemoveWindowSubclass(window, procedure, identifier);
    }
}

#[expect(unsafe_code)]
pub fn call_next_procedure(
    window: WindowHandle,
    message: u32,
    first_parameter: WPARAM,
    second_parameter: LPARAM,
) -> isize {
    unsafe { DefSubclassProc(window, message, first_parameter, second_parameter) }
}

#[expect(unsafe_code)]
pub fn track_nonclient_leave(window: WindowHandle) {
    let mut request = TRACKMOUSEEVENT {
        cbSize: size_of::<TRACKMOUSEEVENT>() as u32,
        dwFlags: TME_LEAVE | TME_NONCLIENT,
        hwndTrack: window,
        dwHoverTime: 0,
    };
    unsafe {
        TrackMouseEvent(&mut request);
    }
}

#[expect(unsafe_code)]
pub fn is_maximized(window: WindowHandle) -> bool {
    unsafe { IsZoomed(window) != 0 }
}

#[expect(unsafe_code)]
pub fn is_minimized(window: WindowHandle) -> bool {
    unsafe { IsIconic(window) != 0 }
}

#[expect(unsafe_code)]
pub fn is_resizable(window: WindowHandle) -> bool {
    let style = unsafe { GetWindowLongW(window, GWL_STYLE) } as u32;
    style & WS_THICKFRAME != 0
}

#[expect(unsafe_code)]
pub fn send_system_command(window: WindowHandle, command: u32) {
    unsafe {
        SendMessageW(window, WM_SYSCOMMAND, command as WPARAM, 0);
    }
}

#[expect(unsafe_code)]
pub fn post_system_command(window: WindowHandle, command: u32) {
    unsafe {
        PostMessageW(window, WM_SYSCOMMAND, command as WPARAM, 0);
    }
}

#[expect(unsafe_code)]
pub fn hide_window(window: WindowHandle) {
    unsafe {
        SetWindowPos(
            window,
            null_mut(),
            0,
            0,
            0,
            0,
            SWP_HIDEWINDOW | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        );
    }
}

#[expect(unsafe_code)]
fn window_origin(window: WindowHandle) -> Result<(i32, i32), WindowChromeError> {
    let mut rectangle = RECT {
        left: 0,
        top: 0,
        right: 0,
        bottom: 0,
    };
    let succeeded = unsafe { GetWindowRect(window, &mut rectangle) };
    if succeeded == 0 {
        Err(failed("GetWindowRect"))
    } else {
        Ok((rectangle.left, rectangle.top))
    }
}

#[expect(unsafe_code)]
pub fn cursor_position() -> Result<(i32, i32), WindowChromeError> {
    let mut point = POINT { x: 0, y: 0 };
    let succeeded = unsafe { GetCursorPos(&mut point) };
    if succeeded == 0 {
        Err(failed("GetCursorPos"))
    } else {
        Ok((point.x, point.y))
    }
}

#[expect(unsafe_code)]
fn system_menu(window: WindowHandle) -> *mut c_void {
    unsafe { GetSystemMenu(window, 0) }
}

#[expect(unsafe_code)]
fn set_item_state(menu: *mut c_void, command: u32, is_enabled: bool) {
    let flag = if is_enabled { MF_ENABLED } else { MF_GRAYED };
    unsafe {
        EnableMenuItem(menu, command, MF_BYCOMMAND | flag);
    }
}

#[expect(unsafe_code)]
fn foreground(window: WindowHandle) {
    unsafe {
        SetForegroundWindow(window);
    }
}

#[expect(unsafe_code)]
fn track_menu(menu: *mut c_void, window: WindowHandle, horizontal: i32, vertical: i32) -> u32 {
    unsafe {
        TrackPopupMenuEx(
            menu,
            TPM_RETURNCMD | TPM_LEFTBUTTON,
            horizontal,
            vertical,
            window,
            null(),
        ) as u32
    }
}

pub fn show_system_menu(
    window: WindowHandle,
    states: SystemMenuItemStates,
    placement: MenuPlacement,
) -> Result<bool, WindowChromeError> {
    let (horizontal, vertical) = match placement {
        MenuPlacement::Pointer => cursor_position()?,
        MenuPlacement::WindowOrigin => window_origin(window)?,
    };
    let menu = system_menu(window);
    if menu.is_null() {
        return Err(failed("GetSystemMenu"));
    }
    set_item_state(menu, SC_RESTORE, states.is_restore_enabled);
    set_item_state(menu, SC_MAXIMIZE, states.is_maximize_enabled);
    set_item_state(menu, SC_MOVE, states.is_move_enabled);
    set_item_state(menu, SC_SIZE, states.is_size_enabled);
    set_item_state(menu, SC_MINIMIZE, states.is_minimize_enabled);
    foreground(window);
    let command = track_menu(menu, window, horizontal, vertical);
    if command == 0 {
        return Ok(false);
    }
    post_system_command(window, command);
    Ok(true)
}
