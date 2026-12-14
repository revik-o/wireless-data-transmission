use crate::ClipboardError;

pub trait ClipboardAccess: Send {
    fn read_text(&self) -> Result<Option<String>, ClipboardError>;

    fn write_text(&mut self, text: String) -> Result<(), ClipboardError>;
}
