use tauri::Url;

pub(crate) const PROTOCOL_ORIGIN_URL: &str = if cfg!(windows) {
    "http://tauri.localhost/"
} else {
    "tauri://localhost/"
};

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ApplicationOrigin {
    scheme: String,
    host: String,
    port: Option<u16>,
}

impl ApplicationOrigin {
    pub fn of(url: &Url) -> Option<Self> {
        Some(Self {
            scheme: url.scheme().to_owned(),
            host: url.host_str()?.to_ascii_lowercase(),
            port: url.port_or_known_default(),
        })
    }

    pub fn contains(&self, url: &Url) -> bool {
        Self::of(url).is_some_and(|candidate| candidate == *self)
    }
}

#[cfg(test)]
mod tests {
    use tauri::Url;

    use super::ApplicationOrigin;

    fn origin(text: &str) -> ApplicationOrigin {
        ApplicationOrigin::of(&Url::parse(text).unwrap()).unwrap()
    }

    fn url(text: &str) -> Url {
        Url::parse(text).unwrap()
    }

    #[test]
    fn a_url_with_the_same_scheme_host_and_port_is_inside() {
        assert!(origin("http://localhost:4200/").contains(&url("http://localhost:4200/index.html?language=ru")));
    }

    #[test]
    fn another_port_is_outside() {
        assert!(!origin("http://localhost:4200/").contains(&url("http://localhost:4201/")));
    }

    #[test]
    fn another_scheme_is_outside() {
        assert!(!origin("http://localhost:4200/").contains(&url("https://localhost:4200/")));
    }

    #[test]
    fn another_host_that_only_starts_with_the_same_text_is_outside() {
        assert!(!origin("tauri://localhost/").contains(&url("tauri://localhost.evil.example/")));
    }

    #[test]
    fn a_user_information_trick_does_not_change_the_host() {
        assert!(!origin("tauri://localhost/").contains(&url("tauri://localhost@evil.example/")));
    }

    #[test]
    fn the_default_port_equals_the_explicit_default_port() {
        assert!(origin("https://example.test/").contains(&url("https://example.test:443/")));
    }

    #[test]
    fn a_url_without_a_host_is_outside() {
        assert!(!origin("tauri://localhost/").contains(&url("about:blank")));
        assert!(ApplicationOrigin::of(&url("data:text/html,x")).is_none());
    }

    #[test]
    fn the_host_comparison_ignores_letter_case() {
        assert!(origin("http://LOCALHOST:4200/").contains(&url("http://localhost:4200/")));
    }
}
