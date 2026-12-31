from pathlib import Path
for mode in ['old','new']:
 s=Path(mode+'/src/ui/render_image/viewer.rs').read_text()
 start=s.index('static LOADER:')
 end=s.index('// Zoom is relative')
 t=s[start:end].replace('fn open_with<B:', 'pub(super) fn open_with<B:').replace('static LOADER:', 'pub(super) static LOADER:')
 t=t.replace('pub(in crate::ui)', 'pub(super)')
 t=t.replace('    area: Rc<Cell<Bounds<Pixels>>>,\n    transform: Transform,\n    drag: Option<Point<Pixels>>,\n','')
 t += '''
impl Render for Viewer {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        div().child(match &self.result {
            None => "loading".into(),
            Some(Err(s)) => s.clone(),
            Some(Ok(b)) => format!("loaded {}",b.0).into(),
        })
    }
}
'''
 Path(mode+'.rs').write_text('use super::*;\n'+t)
