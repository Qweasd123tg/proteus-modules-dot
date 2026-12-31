#[derive(Clone,Debug)]
enum TextSource {
    Owned(String),
    Shared(Arc<str>),
}
impl TextSource {
    fn as_str(&self) -> &str {
        match self {
            Self::Owned(text) => text,
            Self::Shared(text) => text,
        }
    }
    fn from_borrowed(text: &str) -> Self {
        if text.len() >= 16 * 1024 {
            Self::Shared(Arc::from(text))
        } else {
            Self::Owned(text.to_owned())
        }
    }
}
impl std::ops::Deref for TextSource {
    type Target = str;
    fn deref(&self) -> &str { self.as_str() }
}
impl PartialEq for TextSource {
    fn eq(&self, other: &Self) -> bool { self.as_str() == other.as_str() }
}
impl<'de> Deserialize<'de> for TextSource {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct TextVisitor;
        impl<'de> serde::de::Visitor<'de> for TextVisitor {
            type Value = TextSource;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("a string")
            }
            fn visit_str<E: serde::de::Error>(self, text: &str) -> Result<Self::Value, E> {
                Ok(TextSource::from_borrowed(text))
            }
            fn visit_string<E: serde::de::Error>(self, text: String) -> Result<Self::Value, E> {
                Ok(TextSource::Owned(text))
            }
            fn visit_bytes<E: serde::de::Error>(self, bytes: &[u8]) -> Result<Self::Value, E> {
                match std::str::from_utf8(bytes) {
                    Ok(text) => self.visit_str(text),
                    Err(_) => Err(E::invalid_value(serde::de::Unexpected::Bytes(bytes), &self)),
                }
            }
            fn visit_byte_buf<E: serde::de::Error>(self, bytes: Vec<u8>) -> Result<Self::Value, E> {
                match String::from_utf8(bytes) {
                    Ok(text) => self.visit_string(text),
                    Err(error) => Err(E::invalid_value(serde::de::Unexpected::Bytes(&error.into_bytes()), &self)),
                }
            }
        }
        deserializer.deserialize_string(TextVisitor)
    }
}
