pub const FIRST_WINDOWS_11_BUILD: u32 = 22000;

pub fn supports_snap_layouts(build_number: u32) -> bool {
    build_number >= FIRST_WINDOWS_11_BUILD
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn windows_10_builds_have_no_snap_layouts() {
        assert!(!supports_snap_layouts(19045));
        assert!(!supports_snap_layouts(21999));
    }

    #[test]
    fn windows_11_builds_have_snap_layouts() {
        assert!(supports_snap_layouts(22000));
        assert!(supports_snap_layouts(26200));
    }
}
