#[derive(Clone,Debug,Deserialize,PartialEq)]
#[serde(tag="type",rename_all="snake_case",deny_unknown_fields)]
enum Node {
 Stack {#[serde(default)] direction: Direction, #[serde(default)] gap:Gap, #[serde(default)] transition:Option<String>, #[serde(default)] popup_layout:Option<serde_json::Value>, #[serde(default)] children:Vec<Node>},
    Text {
        text: TextSource,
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

#[derive(Deserialize)]
#[serde(tag="type",rename_all="snake_case",deny_unknown_fields)]
enum Incoming{View{#[serde(default)]source_revision:Option<u64>,#[serde(default)]content_render:Option<serde_json::Value>,#[serde(default)]title:Option<String>,#[serde(default)]keys:std::collections::HashMap<String,String>,session_dir:Option<std::path::PathBuf>,view:String,root:Node,#[serde(default)]sequence:u64}}
