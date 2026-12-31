"""Generate exact source-linked phase slices; no build or execution of Rust."""
from pathlib import Path
import hashlib
F=Path(__file__).resolve().parent
P=F.parent/'source-proof'
def checked(name,blob):
    b=(P/name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob,name
    return b.decode()
def section(s,a,b):
    i=s.index(a);return s[i:s.index(b,i)]
def write(name,content):
    with (F/name).open('x') as f:f.write(content)
model=checked('model.rs','eb4f39c42df876c4abed44e3a6af2c0abeee4b48')
types=section(model,'#[derive(Clone, Copy, Debug, PartialEq, Eq)]\npub enum MediaKind','/// `isPlayableVideo`')
write('media/model.rs','//! Exact MediaKind, MediaItem and MIME helpers.\nuse crate::path::Flavor;\nuse opencode_api_types::LocationRef;\n\n'+types)
write('path.rs',checked('path.rs','7f6ede6fd52441bf208e0a1d445f19c9f04b791e'))
ui_attach=checked('ui-attach.rs','cb0c96cc85e6b6f0bb8c3ae5e2ac906366f5c643')
write('uri.rs','use base64::Engine;\n\n'+section(ui_attach,'/// Encode directly into the owned data URI','/// The original data payload'))
for name,file,blob in [('old','attach.before.rs','ae2fb42b768801765d8aa588ee3ad3515051b175'),
                       ('new','attach.after.rs','0d97183c86ed7d18ff07f927025f4a77ce98f532')]:
    s=checked(file,blob)
    projection=section(s,'/// The draft\'s images and videos (`draftMedia`)','/// `prompt.images.view`:')
    key=section(s,'/// Only own the file captions when something changed.','#[test]')
    shown=section(s,'/// Files, height, and option used by the preview cache.','impl Previews {')
    body=section(s,'        let changed = update_preview_key(&mut self.rendered.borrow_mut()','        self.root.visible(!items.is_empty());')
    def replace(a,b):
        global body
        assert body.count(a)==1,(name,a)
        body=body.replace(a,b)
    replace('&mut self.rendered.borrow_mut(), &prompt.prompt.borrow()', 'rendered, prompt')
    replace('if !changed && *shown_width == width {\n            return;','if !changed && *shown_width == width {\n            return Update::Skipped;')
    body=body.replace('&prompt.prompt.borrow()', 'prompt').replace('tui.startup.args.local','local')
    replace('        if **shown == items && *shown_width == width && *shown_height == height {\n            return;', '        observe(shown.as_slice(), &items);\n        if **shown == items && *shown_width == width && *shown_height == height {\n            return Update::Unchanged { projected: enabled };')
    write(name+'.rs','''//! Exact product projection, preview key and gate in a narrow fixture shell.
use serde_json::Value;
use std::rc::Rc;
use crate::{Update, media::model::MediaItem};

'''+projection+key+shown+'''pub(super) struct State {
    pub shown: Rc<Vec<MediaItem>>,
    width: u16,
    height: u16,
    rendered: Option<Shown>,
}
impl State {
    pub fn new() -> Self {
        Self { shown: Rc::new(Vec::new()), width: 0, height: 0, rendered: None }
    }
    pub fn update(
        &mut self, prompt: &Value, width: u16, height: u16, enabled: bool, local: bool,
        mut observe: impl FnMut(&[MediaItem], &[MediaItem]),
    ) -> Update {
        // Actual update_media gate and projection. RefCell, widgets, Strip
        // and click closure are deliberately outside this phase. The old shown
        // Rc remains owned through construction and exact equality comparison.
        let Self { shown, width: shown_width, height: shown_height, rendered } = self;
'''+body+'''        let items = Rc::new(items);
        (*shown, *shown_width, *shown_height) = (items, width, height);
        Update::Replaced { projected: enabled }
    }
}
''')
print('exact projection/key/model/path/URI slices generated')
