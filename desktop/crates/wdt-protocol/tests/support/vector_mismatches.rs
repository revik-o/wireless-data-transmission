use std::fmt::Debug;

#[derive(Default)]
pub struct VectorMismatches(Vec<String>);

impl VectorMismatches {
    pub fn compare<Value: PartialEq + Debug>(&mut self, subject: &str, expected: &Value, actual: &Value) {
        if expected != actual {
            self.0
                .push(format!("{subject}: expected {expected:?}, actual {actual:?}"));
        }
    }

    pub fn assert_none(&self) {
        assert!(
            self.0.is_empty(),
            "{} vector mismatches:\n{}",
            self.0.len(),
            self.0.join("\n")
        );
    }
}
