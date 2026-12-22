use std::net::Ipv4Addr;

use crate::{
    DeviceName, LocalAddressPolicy, LocalSubnet, LowercaseHexDigest, PairingToken, ProtocolError, ProtocolLimits,
    TcpPort,
};

const URI_PREFIX: &str = "wdt://pair?";
const SUPPORTED_VERSION: &str = "1";
const QUERY_PUNCTUATION: &[u8] = b"-._~!$&'()*+,;=:@/?";

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct QrPairingCode {
    pub host: Ipv4Addr,
    pub port: TcpPort,
    pub fingerprint: LowercaseHexDigest,
    pub token: PairingToken,
    pub name: DeviceName,
}

impl QrPairingCode {
    pub fn parse(uri: &str, local_subnets: &[LocalSubnet]) -> Result<Self, ProtocolError> {
        let query = Self::query_of(uri)?;
        let parameters: Vec<(&str, &str)> = query
            .split('&')
            .map(|parameter| parameter.split_once('=').ok_or(ProtocolError::InvalidQrCode))
            .collect::<Result<_, _>>()?;
        let version = Self::single(&parameters, "version")?;
        ProtocolError::qr_code_unless(Self::is_version_number(version))?;
        if version != SUPPORTED_VERSION {
            return Err(ProtocolError::NewerVersionQrCode);
        }
        let host = Self::single(&parameters, "host")?
            .parse::<Ipv4Addr>()
            .map_err(|_| ProtocolError::InvalidQrCode)?;
        let code = Self::builder()
            .host(host)
            .port(Self::parse_port(Self::single(&parameters, "port")?)?)
            .fingerprint(Self::parse_text(
                Self::single(&parameters, "fingerprint")?,
                LowercaseHexDigest::new,
            )?)
            .token(Self::parse_text(
                Self::single(&parameters, "token")?,
                PairingToken::new,
            )?)
            .name(Self::decode_name(Self::single(&parameters, "name")?)?)
            .build();
        LocalAddressPolicy::check(code.host, local_subnets)?;
        Ok(code)
    }

    fn query_of(uri: &str) -> Result<&str, ProtocolError> {
        ProtocolError::qr_code_unless(uri.is_ascii() && uri.len() <= ProtocolLimits::MAXIMUM_QR_URI_BYTES)?;
        let query = uri.strip_prefix(URI_PREFIX).ok_or(ProtocolError::InvalidQrCode)?;
        ProtocolError::qr_code_unless(Self::is_valid_query_syntax(query))?;
        Ok(query)
    }

    fn is_valid_query_syntax(query: &str) -> bool {
        let bytes = query.as_bytes();
        let mut position = 0;
        while position < bytes.len() {
            let byte = bytes[position];
            if byte == b'%' {
                let is_escape = bytes
                    .get(position + 1..position + 3)
                    .is_some_and(|digits| digits.iter().all(u8::is_ascii_hexdigit));
                if !is_escape {
                    return false;
                }
                position += 3;
            } else if byte.is_ascii_alphanumeric() || QUERY_PUNCTUATION.contains(&byte) {
                position += 1;
            } else {
                return false;
            }
        }
        true
    }

    fn single<'uri>(parameters: &[(&'uri str, &'uri str)], name: &str) -> Result<&'uri str, ProtocolError> {
        let mut matching = parameters.iter().filter(|(key, _)| *key == name);
        match (matching.next(), matching.next()) {
            (Some((_, value)), None) => Ok(value),
            _ => Err(ProtocolError::InvalidQrCode),
        }
    }

    fn is_version_number(text: &str) -> bool {
        text.bytes().all(|byte| byte.is_ascii_digit()) && !text.is_empty() && !text.starts_with('0')
    }

    fn parse_port(text: &str) -> Result<TcpPort, ProtocolError> {
        let has_plain_digits = text.bytes().all(|byte| byte.is_ascii_digit()) && !text.starts_with('0');
        ProtocolError::qr_code_unless(has_plain_digits)?;
        let port = text.parse::<u64>().map_err(|_| ProtocolError::InvalidQrCode)?;
        TcpPort::new(port).map_err(|_| ProtocolError::InvalidQrCode)
    }

    fn parse_text<Parsed>(
        text: &str,
        constructor: fn(String) -> Result<Parsed, ProtocolError>,
    ) -> Result<Parsed, ProtocolError> {
        constructor(text.to_owned()).map_err(|_| ProtocolError::InvalidQrCode)
    }

    fn decode_name(encoded: &str) -> Result<DeviceName, ProtocolError> {
        let bytes = encoded.as_bytes();
        let mut decoded = Vec::with_capacity(bytes.len());
        let mut position = 0;
        while position < bytes.len() {
            if bytes[position] == b'%' {
                let digits = bytes
                    .get(position + 1..position + 3)
                    .ok_or(ProtocolError::InvalidQrCode)?;
                let digits = std::str::from_utf8(digits).map_err(|_| ProtocolError::InvalidQrCode)?;
                decoded.push(u8::from_str_radix(digits, 16).map_err(|_| ProtocolError::InvalidQrCode)?);
                position += 3;
            } else {
                decoded.push(bytes[position]);
                position += 1;
            }
        }
        let name = String::from_utf8(decoded).map_err(|_| ProtocolError::InvalidQrCode)?;
        DeviceName::new(name).map_err(|_| ProtocolError::InvalidQrCode)
    }
}

#[cfg(test)]
mod tests {
    use super::QrPairingCode;
    use crate::ProtocolError;

    const TEMPLATE: &str = "wdt://pair?version=1&host=192.168.1.20&port=47002&fingerprint=7c1c0c628ed61a161c08d51fd9c758baa80dca28b0c0a87811996c8f3301919b&token=JBSWY3DPEHPK3PXPJBSWY3DPEE&name=NAME";

    fn parse_with_name(name: &str) -> Result<QrPairingCode, ProtocolError> {
        QrPairingCode::parse(&TEMPLATE.replace("NAME", name), &[])
    }

    #[test]
    fn compares_names_without_percent_decoding() {
        let uri = TEMPLATE.replace("host=", "%68ost=").replace("NAME", "Phone");

        assert_eq!(QrPairingCode::parse(&uri, &[]), Err(ProtocolError::InvalidQrCode));
    }

    #[test]
    fn refuses_a_part_without_an_equals_sign() {
        let uri = format!("{}&flag", TEMPLATE.replace("NAME", "Phone"));

        assert_eq!(QrPairingCode::parse(&uri, &[]), Err(ProtocolError::InvalidQrCode));
    }

    #[test]
    fn refuses_characters_that_a_query_does_not_allow_and_bad_escapes() {
        for name in ["a b", "a\u{1}b", "a%0", "a%G1", "a%", "a[b]", "a\"b", "a<b", "a\\b"] {
            assert_eq!(
                parse_with_name(name).err(),
                Some(ProtocolError::InvalidQrCode),
                "{name:?}"
            );
        }
    }

    #[test]
    fn keeps_a_plus_sign_and_accepts_control_and_bidirectional_characters_in_the_name() {
        assert_eq!(parse_with_name("a+b").unwrap().name.as_text(), "a+b");
        assert_eq!(
            parse_with_name("a%00b%0A%E2%80%AE").unwrap().name.as_text(),
            "a\0b\n\u{202e}"
        );
    }

    #[test]
    fn refuses_a_name_that_decodes_to_invalid_utf8() {
        assert_eq!(parse_with_name("a%FF").err(), Some(ProtocolError::InvalidQrCode));
    }

    #[test]
    fn allows_the_punctuation_of_a_query_in_other_parameters_without_changing_the_result() {
        let uri = format!(
            "{}&x=a:b@c/d?e;f,g'h(i)j*k$l!m~n.o_p-q",
            TEMPLATE.replace("NAME", "Phone")
        );

        assert!(QrPairingCode::parse(&uri, &[]).is_ok());
    }
}
