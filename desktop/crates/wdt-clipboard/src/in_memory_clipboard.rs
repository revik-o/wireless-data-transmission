use crate::{ClipboardAccess, ClipboardError};

#[derive(Debug, Default)]
pub struct InMemoryClipboard {
    text: Option<String>,
}

impl ClipboardAccess for InMemoryClipboard {
    fn read_text(&self) -> Result<Option<String>, ClipboardError> {
        Ok(self.text.clone())
    }

    fn write_text(&mut self, text: String) -> Result<(), ClipboardError> {
        self.text = Some(text);
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::InMemoryClipboard;
    use crate::ClipboardAccess;

    #[test]
    fn reads_back_the_text_that_was_written() {
        let mut clipboard = InMemoryClipboard::default();

        let before_write = clipboard.read_text().unwrap();
        clipboard.write_text("shared snippet".to_owned()).unwrap();
        let after_write = clipboard.read_text().unwrap();

        assert_eq!(before_write, None);
        assert_eq!(after_write.as_deref(), Some("shared snippet"));
    }
}
