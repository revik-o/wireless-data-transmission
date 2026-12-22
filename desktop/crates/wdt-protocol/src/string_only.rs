use serde::de::value::StrDeserializer;
use serde::{Deserialize, Deserializer};

pub(crate) trait StringBody<'de>: Sized {
    fn deserialize_body<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error>;
}

pub(crate) fn deserialize_string<'de, D: Deserializer<'de>, T: StringBody<'de>>(
    deserializer: D,
) -> Result<T, D::Error> {
    let text = String::deserialize(deserializer)?;
    T::deserialize_body(StrDeserializer::<D::Error>::new(&text))
}

macro_rules! wire_string {
    ($name:ident) => {
        impl<'de> $crate::string_only::StringBody<'de> for $name {
            fn deserialize_body<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
                $name::deserialize(deserializer)
            }
        }

        impl<'de> serde::Deserialize<'de> for $name {
            fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
                $crate::string_only::deserialize_string(deserializer)
            }
        }

        impl serde::Serialize for $name {
            fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
                $name::serialize(self, serializer)
            }
        }
    };
}

pub(crate) use wire_string;
