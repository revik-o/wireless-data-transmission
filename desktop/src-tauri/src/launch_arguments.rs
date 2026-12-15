use std::path::PathBuf;

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct LaunchArguments {
    file_paths: Vec<PathBuf>,
}

impl LaunchArguments {
    pub fn parse(arguments: impl IntoIterator<Item = String>) -> Self {
        let file_paths = arguments
            .into_iter()
            .filter(|argument| !argument.starts_with("--") && !argument.is_empty())
            .map(PathBuf::from)
            .collect();
        Self { file_paths }
    }

    pub fn file_paths(&self) -> &[PathBuf] {
        &self.file_paths
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::LaunchArguments;

    fn parse(arguments: &[&str]) -> LaunchArguments {
        LaunchArguments::parse(arguments.iter().map(|argument| (*argument).to_owned()))
    }

    #[test]
    fn no_arguments_give_no_file_paths() {
        assert_eq!(parse(&[]).file_paths(), [] as [PathBuf; 0]);
    }

    #[test]
    fn plain_arguments_are_file_paths_in_order() {
        let arguments = parse(&["/home/user/a.txt", "relative/b.txt"]);

        assert_eq!(
            arguments.file_paths(),
            [PathBuf::from("/home/user/a.txt"), PathBuf::from("relative/b.txt")]
        );
    }

    #[test]
    fn flags_and_empty_arguments_are_skipped() {
        let arguments = parse(&["--background", "", "/home/user/a.txt"]);

        assert_eq!(arguments.file_paths(), [PathBuf::from("/home/user/a.txt")]);
    }
}
