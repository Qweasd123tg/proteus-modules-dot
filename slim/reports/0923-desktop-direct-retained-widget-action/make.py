"""Use actual action, lifecycle and stepper excerpts with typed weak-entity/transport doubles."""
import sys,hashlib
from pathlib import Path
root,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
d=root/'src/ui/extensions/declarative'
fields=(d/'fields.rs').read_text();view=(d/'view.rs').read_text();steps=(d/'steps.rs').read_text()
widget=(d/'widget_action.rs').read_text()
proto=(root/'src/declarative/protocol.rs').read_text()
def item(s,key):
 i=s.index(key);j=s.index('{',i)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[i:j]
old='fn widget_action(' in fields
call='self.widget_action(action, cx)' if old else 'WidgetAction::for_view(action, cx.weak_entity())'
assert fields.count(call)==5
factory=fields[fields.index('impl DeclarativeView {\n    fn widget_action('):].strip() if old else ''
view_code='impl DeclarativeView {\n'+'\n'.join(item(view,k) for k in ('pub(super) fn act(', 'pub(super) fn send_action('))+'\n}'
adapter='impl DeclarativeView {\nfn test_action(&self, action:&str,cx:&mut Context<Self>)->WidgetAction{'+call+'}\n}\n'
payload='#[derive(serde::Serialize)]\n#[serde(tag="type",rename_all="snake_case")]\nenum Outgoing {\n'+item(proto,'    Action {')+'\n}\n'
release=item(steps,'let finish = move |_: &MouseUpEvent')
step=item(steps,'pub(super) struct Stepper')+'\nimpl Stepper {\n'+'\n'.join(item(steps,k) for k in ('pub fn new(', 'pub(super) fn sync_options(', 'fn scrub_to(', 'fn finish_scrub('))+'''
    fn replay_release(this: &Rc<RefCell<Self>>, revision:u64, cx:&mut App) {
        let release=WeakEntity(Rc::downgrade(this));
        '''+release+''';
        finish(&MouseUpEvent, &mut Window, cx);
    }
}
'''
files={'widget_action.rs':widget,'source.rs':'\n'.join([factory,view_code,adapter,payload,step,f'const DIRECT:bool={str(not old).lower()};'])}
for name,code in files.items():(out/name).write_text(code)
(out/'main.rs').write_text(Path(__file__).with_name('host.rs').read_text())
print(root.name,hashlib.sha256(''.join(files.values()).encode()).hexdigest())
