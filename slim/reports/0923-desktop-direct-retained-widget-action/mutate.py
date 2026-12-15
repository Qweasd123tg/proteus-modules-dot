"""Negative local dispatch/ownership probes on the generated fixture only."""
import sys
from pathlib import Path
mut={
 'drop-rebind-name':('widget_action.rs','name.clone_into(&mut self.name);','let _ = name;'),
 'omit-json-null':('widget_action.rs','view.act(self.name.clone(), Some(value), cx)','view.act(self.name.clone(), (!value.is_null()).then_some(value), cx)'),
 'drop-live-view':('widget_action.rs','            view,','            view: WeakEntity::new_invalid(),'),
 'invert-row-payload':('widget_action.rs','{"id": id, "event": event}','{"id": event, "event": id}'),
 'add-owner-allocation':('widget_action.rs','pub(super) fn for_view(name: &str, view: WeakEntity<DeclarativeView>) -> Self {','pub(super) fn for_view(name: &str, view: WeakEntity<DeclarativeView>) -> Self {\n        let boxed = Box::new(view.clone());\n        std::hint::black_box(&boxed);'),
 'accept-stale-stepper-release':('source.rs','if this.input_revision == revision {','if true || this.input_revision == revision {'),
 'advance-after-failed-send':('source.rs','Err(error) => {\n                self.action_failure','Err(error) => {\n                self.action_sequence = sequence;\n                self.action_failure'),
 'skip-resize-after-send':('source.rs','                cx.emit(WillResize);',''),
}
if sys.argv[1]=='list':print('\n'.join(mut));sys.exit()
name,a,b=mut[sys.argv[1]]
p=Path(sys.argv[2])/name;s=p.read_text()
assert s.count(a)==1,(a,s.count(a));p.write_text(s.replace(a,b))
