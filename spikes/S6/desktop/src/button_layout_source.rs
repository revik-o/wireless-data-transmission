use serde::Serialize;

use crate::button_layout::{ButtonLayout, from_kwin_letters};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum LayoutSource {
    PortalButtonPlacement,
    PortalGnomeButtonLayout,
    KdeKwinrc,
    Default,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct ResolvedButtonLayout {
    pub layout: ButtonLayout,
    pub source: LayoutSource,
    pub portal_failure: Option<String>,
}

#[derive(Debug, Clone, bon::Builder)]
pub struct LayoutInputs {
    pub is_kde_session: bool,
    pub portal_placement: Option<ButtonLayout>,
    pub portal_gnome_layout: Option<ButtonLayout>,
    pub kwinrc_keys: Option<(Option<String>, Option<String>)>,
    pub portal_failure: Option<String>,
}

pub fn resolve_button_layout(inputs: LayoutInputs) -> ResolvedButtonLayout {
    let (layout, source) = if let Some(layout) = inputs.portal_placement {
        (layout, LayoutSource::PortalButtonPlacement)
    } else if inputs.is_kde_session {
        let (buttons_on_left, buttons_on_right) = inputs.kwinrc_keys.unwrap_or_default();
        (
            from_kwin_letters(buttons_on_left.as_deref(), buttons_on_right.as_deref()),
            LayoutSource::KdeKwinrc,
        )
    } else if let Some(layout) = inputs.portal_gnome_layout {
        (layout, LayoutSource::PortalGnomeButtonLayout)
    } else {
        (ButtonLayout::default(), LayoutSource::Default)
    };
    ResolvedButtonLayout::builder()
        .layout(layout)
        .source(source)
        .maybe_portal_failure(inputs.portal_failure)
        .build()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::button_layout::WindowButton;

    fn close_only_on_the_left() -> ButtonLayout {
        ButtonLayout {
            leading: vec![WindowButton::Close],
            trailing: Vec::new(),
        }
    }

    #[test]
    fn prefers_the_portal_button_placement() {
        let resolved = resolve_button_layout(
            LayoutInputs::builder()
                .is_kde_session(true)
                .portal_placement(close_only_on_the_left())
                .portal_gnome_layout(ButtonLayout::default())
                .kwinrc_keys((Some("X".to_string()), None))
                .build(),
        );
        assert_eq!(resolved.source, LayoutSource::PortalButtonPlacement);
        assert_eq!(resolved.layout, close_only_on_the_left());
    }

    #[test]
    fn a_kde_session_reads_kwinrc_even_when_a_portal_serves_the_gnome_key() {
        let resolved = resolve_button_layout(
            LayoutInputs::builder()
                .is_kde_session(true)
                .portal_gnome_layout(ButtonLayout::default())
                .kwinrc_keys((Some("X".to_string()), Some(String::new())))
                .build(),
        );
        assert_eq!(resolved.source, LayoutSource::KdeKwinrc);
        assert_eq!(resolved.layout, close_only_on_the_left());
    }

    #[test]
    fn a_kde_session_without_kwinrc_keys_gets_the_right_side_default() {
        let resolved = resolve_button_layout(LayoutInputs::builder().is_kde_session(true).build());
        assert_eq!(resolved.source, LayoutSource::KdeKwinrc);
        assert_eq!(resolved.layout, ButtonLayout::default());
    }

    #[test]
    fn other_desktops_use_the_gnome_button_layout_key_then_the_default() {
        let gnome = resolve_button_layout(
            LayoutInputs::builder()
                .is_kde_session(false)
                .portal_gnome_layout(close_only_on_the_left())
                .build(),
        );
        assert_eq!(gnome.source, LayoutSource::PortalGnomeButtonLayout);
        let fallback = resolve_button_layout(
            LayoutInputs::builder()
                .is_kde_session(false)
                .portal_failure("no portal".to_string())
                .build(),
        );
        assert_eq!(fallback.source, LayoutSource::Default);
        assert_eq!(fallback.layout, ButtonLayout::default());
        assert_eq!(fallback.portal_failure.as_deref(), Some("no portal"));
    }
}
