use rusqlite::Connection;

use crate::StorageError;

#[derive(Debug)]
pub struct Database {
    connection: Connection,
}

impl Database {
    pub fn open_in_memory() -> Result<Self, StorageError> {
        Ok(Self {
            connection: Connection::open_in_memory()?,
        })
    }

    pub fn sqlite_version(&self) -> Result<String, StorageError> {
        Ok(self
            .connection
            .query_row("SELECT sqlite_version()", [], |row| row.get(0))?)
    }
}

#[cfg(test)]
mod tests {
    use super::Database;

    #[test]
    fn in_memory_database_reports_the_bundled_sqlite_version() {
        let database = Database::open_in_memory().unwrap();

        let version = database.sqlite_version().unwrap();

        assert!(version.starts_with("3."), "unexpected sqlite version {version}");
    }
}
