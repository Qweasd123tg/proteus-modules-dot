#[derive(Clone, Debug, Deserialize, PartialEq)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Node {
Code {
        id: String,
        text: Arc<String>,
        language: String,
        #[serde(default)]
        height: Option<f32>,
        /// Naturally tall readonly code in a parent scroll area.
        #[serde(default)]
        embedded: bool,
        /// Soft-wraps long lines and hides line numbers, for prose and logs.
        #[serde(default)]
        wrap: bool,
    },
}
