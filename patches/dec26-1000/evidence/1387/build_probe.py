from pathlib import Path
p=Path(__file__).parent
before=(p/'before/search.rs').read_text()
after=(p/'after/search.rs').read_text()
catalog=(p/'catalog.rs').read_text()
finder=before[before.index("struct Finder {"):before.index("/// The ID destination")]
# actual Finder uses these minimal projected values, no UI; phase benchmark
prefix="""use std::{borrow::Cow,collections::{HashMap,HashSet},hint::black_box,time::Instant};
use proteus_contracts::app_protocol::config_builder::{ConfigBuilderModule,ConfigBuilderSnapshot,ConfigBuilderSlot};
use proteus_contracts::domain::{ConfigField,ConfigValueSchema,ModuleConfigSchema};
const LIMIT:usize=60;
const MODEL_SLOT:&str="model";
const HOOK_SLOT:&str="hook";
mod spot {
  pub struct Destination {pub page:u8,pub spot:Option<String>}
}
struct Hit {title:String,place:String,target:spot::Destination}
impl Hit {fn new(title:&str,place:&str)->Self {Self{title:title.into(),place:place.into(),target:spot::Destination{page:0,spot:None}}}}
"""
old=catalog[catalog.index('pub fn find_slot'):catalog.index('/// Every export')]
old+=catalog[catalog.index("pub struct ModuleInfo"):catalog.index("/// Saved keys")]
old+=catalog[catalog.index("pub fn module_info"):catalog.index("pub fn selected_module")]
new=after[after.index('fn module_schemas('):after.index('impl SettingsView {',after.index('fn module_schemas('))]
(p/'extracted.rs').write_text(prefix+finder+old+new)
