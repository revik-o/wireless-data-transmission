use std::error::Error;
use std::path::{Path, PathBuf};

use toml::Table;

pub fn workspace_directory() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

pub fn read_manifest(path: &Path) -> Result<Table, Box<dyn Error>> {
    Ok(std::fs::read_to_string(path)?.parse::<Table>()?)
}
