use std::fs::OpenOptions;

#[cfg(target_os = "linux")]
use crate::link_refusing_open_options_linux::apply as apply_platform_flags;
#[cfg(target_os = "windows")]
use crate::link_refusing_open_options_windows::apply as apply_platform_flags;

pub struct LinkRefusingOpenOptions;

impl LinkRefusingOpenOptions {
    pub fn apply(options: &mut OpenOptions) {
        apply_platform_flags(options);
    }
}
