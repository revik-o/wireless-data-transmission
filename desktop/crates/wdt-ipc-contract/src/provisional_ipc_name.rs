#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ProvisionalIpcName {
    name: &'static str,
    owning_work_package: &'static str,
}

impl ProvisionalIpcName {
    pub const fn new(name: &'static str, owning_work_package: &'static str) -> Self {
        Self {
            name,
            owning_work_package,
        }
    }

    pub const fn name(&self) -> &'static str {
        self.name
    }

    pub const fn owning_work_package(&self) -> &'static str {
        self.owning_work_package
    }
}
