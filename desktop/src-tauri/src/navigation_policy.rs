use tauri::Url;
use tauri::utils::config::Config;

use crate::ApplicationOrigin;

#[derive(Clone, Debug)]
pub struct NavigationPolicy {
    allowed_origins: Vec<ApplicationOrigin>,
}

impl NavigationPolicy {
    pub fn for_application(configuration: &Config) -> Self {
        Self {
            allowed_origins: Self::protocol_origin()
                .into_iter()
                .chain(Self::development_origin(configuration))
                .collect(),
        }
    }

    pub fn allows(&self, url: &Url) -> bool {
        let is_allowed = self.allowed_origins.iter().any(|origin| origin.contains(url));
        if !is_allowed {
            tracing::warn!(
                scheme = url.scheme(),
                "a navigation outside the application origin was denied"
            );
        }
        is_allowed
    }

    #[cfg(dev)]
    fn development_origin(configuration: &Config) -> Option<ApplicationOrigin> {
        configuration.build.dev_url.as_ref().and_then(ApplicationOrigin::of)
    }

    #[cfg(not(dev))]
    fn development_origin(_configuration: &Config) -> Option<ApplicationOrigin> {
        None
    }

    fn protocol_origin() -> Option<ApplicationOrigin> {
        let text = if cfg!(windows) {
            "http://tauri.localhost/"
        } else {
            "tauri://localhost/"
        };
        Url::parse(text).ok().as_ref().and_then(ApplicationOrigin::of)
    }
}

#[cfg(test)]
mod tests {
    use tauri::Url;
    use tauri::test::{mock_builder, mock_context, noop_assets};
    use tauri::{WebviewUrl, WebviewWindowBuilder};

    use super::NavigationPolicy;
    use crate::ApplicationOrigin;

    fn policy() -> NavigationPolicy {
        let application = mock_builder().build(mock_context(noop_assets())).unwrap();
        NavigationPolicy::for_application(application.config())
    }

    #[test]
    fn the_start_url_that_tauri_gives_the_window_is_inside_the_policy() {
        let application = mock_builder().build(mock_context(noop_assets())).unwrap();
        let window = WebviewWindowBuilder::new(&application, "probe", WebviewUrl::App("index.html?language=ru".into()))
            .build()
            .unwrap();

        assert!(NavigationPolicy::for_application(application.config()).allows(&window.url().unwrap()));
        assert!(ApplicationOrigin::of(&window.url().unwrap()).is_some());
    }

    #[test]
    fn an_external_site_is_denied() {
        assert!(!policy().allows(&Url::parse("https://example.test/").unwrap()));
    }

    #[test]
    fn a_file_url_a_data_url_and_a_blank_page_are_denied() {
        let policy = policy();

        assert!(!policy.allows(&Url::parse("file:///etc/passwd").unwrap()));
        assert!(!policy.allows(&Url::parse("data:text/html,<p>x</p>").unwrap()));
        assert!(!policy.allows(&Url::parse("about:blank").unwrap()));
    }

    #[cfg(dev)]
    #[test]
    fn the_development_server_origin_is_allowed_only_in_development_builds_and_only_with_its_port() {
        let mut context = mock_context(noop_assets());
        context.config_mut().build.dev_url = Some(Url::parse("http://localhost:4200/").unwrap());
        let application = mock_builder().build(context).unwrap();
        let policy = NavigationPolicy::for_application(application.config());

        assert!(policy.allows(&Url::parse("http://localhost:4200/index.html?language=uk").unwrap()));
        assert!(!policy.allows(&Url::parse("http://localhost:4201/").unwrap()));
        assert!(!policy.allows(&Url::parse("https://localhost:4200/").unwrap()));
    }

    #[test]
    fn without_a_development_server_the_localhost_of_a_web_scheme_is_denied() {
        assert!(!policy().allows(&Url::parse("http://localhost:4200/").unwrap()));
    }
}
