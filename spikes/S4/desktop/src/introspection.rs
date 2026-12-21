pub fn interface_names(introspection_xml: &str) -> Vec<String> {
    introspection_xml
        .split("<interface name=")
        .skip(1)
        .filter_map(|remainder| {
            let quote = remainder.chars().next()?;
            let body = &remainder[quote.len_utf8()..];
            body.split(quote).next().map(str::to_owned)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::interface_names;

    #[test]
    fn reads_single_quoted_names_as_the_real_service_writes_them() {
        let xml = "<node> <interface name='org.ofono.Manager'>  <method name='GetModems'/> </interface> <interface name='org.freedesktop.DBus.ObjectManager'> </interface></node>";
        assert_eq!(
            interface_names(xml),
            vec!["org.ofono.Manager", "org.freedesktop.DBus.ObjectManager"]
        );
    }

    #[test]
    fn reads_double_quoted_names_as_the_mock_writes_them() {
        let xml = "<node>\n <interface name=\"org.ofono.Manager\">\n </interface>\n</node>";
        assert_eq!(interface_names(xml), vec!["org.ofono.Manager"]);
    }

    #[test]
    fn finds_nothing_in_a_document_without_interfaces() {
        assert!(interface_names("<node/>").is_empty());
    }
}
