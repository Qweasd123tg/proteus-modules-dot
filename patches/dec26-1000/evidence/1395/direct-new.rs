#[derive(Clone,Debug,Deserialize,PartialEq)]
#[serde(tag="type",rename_all="snake_case",deny_unknown_fields)]
enum Node {
    Text {
        #[serde(deserialize_with="shared")] text: Arc<str>,
        /// A label or preview fades at the available width; prose wraps.
        #[serde(default)]
        single_line: bool,
        #[serde(default)]
        tone: Tone,
        #[serde(default)]
        size: TextSize,
        #[serde(default)]
        mono: bool,
    },

}
