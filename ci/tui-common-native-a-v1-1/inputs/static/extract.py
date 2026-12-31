"""New recovery fixture; exact product slices, no native widget code."""
from pathlib import Path
import hashlib, shutil
ROOT = Path(__file__).resolve().parent
PROOF = ROOT.parent.parent / 'source-proof'
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def section(s, a, b):
    i=s.index(a)
    return s[i:s.index(b,i)]
for name, filename, expected in [
    ('old','select.before.rs','f9f6c6bec6cd452e7e67977e7880519084c7fa46'),
    ('new','select.after.rs','e1e907085da954ee59596411a2baf5241aa30623')
]:
    path=PROOF/filename
    assert blob(path)==expected
    s=path.read_text()
    types=section(s,'enum Offered<T> {','struct State<T> {')
    owner=section(s,'enum SharedSource<T> {' if name=='old' else 'fn option_search_keys<T>', 'struct Inner<T> {')
    rank_start=s.index('    fn recompute(&self, options: Offered<T>) {')
    rank=section(s[rank_start:],'        let props = self.props();','        let flatten = props.search.is_some()')
    compact=section(s,'    #[inline(never)]\n    fn compact_dynamic_selection(', '    fn props(&self)')
    read=section(s,'    fn read_options(&self, filter: &str) -> Offered<T> {','    // A live provider is not a static catalog.')
    retire=section(s,'        if self.0.mount_shared.replace(false) {','            // Preserve already mounted shells/lines')
    expr=section(s,'    build(cx, props, Some(SharedSource::Static(', '\n}')
    assert expr.startswith('    build(cx, props, ') and expr.endswith(')')
    expr=expr[len('    build(cx, props, '):-1]
    out='''// Exact production filter ownership and rank slices. Fixture shell only.
use super::{fuzzy, Rc, RefCell, Cell, SelectOption, SelectProps, Route};
'''+types+owner+'''
struct State<T> { filter: String, filtered: Filtered<T> }
struct Inner<T> { props: SelectProps<T>, shared_options: Option<SharedSource<T>>, state: RefCell<State<T>>,
    mount_shared: Cell<bool>, prepared: RefCell<fuzzy::Cache> }
pub(super) struct Select<T>(Inner<T>);
impl<T: Clone + PartialEq + 'static> Select<T> {
    pub(super) fn new(route: Route, options: Rc<Vec<SelectOption<T>>>, threshold: f64) -> Self {
        // Real immutable provider callbacks in the fixture shell.
        let owned_provider: Rc<dyn Fn(&str) -> Vec<SelectOption<T>>> = if route == Route::Owned {
            let source = options.clone();
            Rc::new(move |_| source.as_ref().clone())
        } else { Rc::new(|_| Vec::new()) };
        let shared_options = match route {
            Route::Static => '''+expr+''',
            Route::DynamicFresh => {
                let source = options.clone();
                Some(SharedSource::Dynamic(Rc::new(move |_| Rc::new(source.as_ref().clone()))))
            }
            Route::DynamicShared => {
                let source = options.clone();
                Some(SharedSource::Dynamic(Rc::new(move |_| source.clone())))
            }
            Route::Owned => None,
        };
        let mount_shared = Cell::new(shared_options.is_some());
        Self(Inner { props: SelectProps { skip_filter: false, render_filter: true, filter_threshold: threshold,
            search: None, options: owned_provider }, shared_options, mount_shared,
            prepared: RefCell::default(), state: RefCell::new(State { filter: String::new(), filtered: Filtered::Owned(Vec::new()) }) })
    }
    fn props(&self) -> &SelectProps<T> { &self.0.props }
'''+read+compact+'''    fn recompute(&self, options: Offered<T>) {
'''+rank+'''        state.filtered = filtered;
    }
    pub(super) fn static_filter(&self, value: &str) {
        let options = self.read_options(value);
        self.0.state.borrow_mut().filter = value.to_owned();
        self.recompute(options);
    }
    pub(super) fn owned_filter(&self, value: &str, options: Vec<SelectOption<T>>) {
        self.0.state.borrow_mut().filter = value.to_owned();
        self.recompute(Offered::Owned(options));
    }
    pub(super) fn dynamic_filter(&self, value: &str, options: Rc<Vec<SelectOption<T>>>) {
        self.0.state.borrow_mut().filter = value.to_owned();
        self.recompute(Offered::Shared(options));
    }
    pub(super) fn replace(&self, options: Vec<SelectOption<T>>) {
'''+retire+'''            // Native row reconciliation is outside this fixture.
        }
        self.recompute(Offered::Owned(options));
    }
    pub(super) fn reload(&self) {
        let filter = self.0.state.borrow().filter.clone();
        self.recompute(self.read_options(&filter));
    }
    pub(super) fn len(&self) -> usize { self.0.state.borrow().filtered.len() }
    pub(super) fn values(&self) -> Vec<T> {
        self.0.state.borrow().filtered.iter().map(|option| option.value.clone()).collect()
    }
    // Allocation-free fixture output digest, outside timing. Exact full
    // ordered values remain compared in parity.
    pub(super) fn value_hash(&self) -> u64 where T: std::hash::Hash {
        use std::hash::{DefaultHasher, Hash, Hasher};
        let state = self.0.state.borrow();
        let mut h = DefaultHasher::new();
        state.filtered.len().hash(&mut h);
        for option in state.filtered.iter() { option.value.hash(&mut h); }
        h.finish()
    }
}
'''
    (ROOT/(name+'.rs')).open('x').write(out)
for pre, post, expected in [('fuzzy.rs','fuzzy.rs','d3c25faf894c5c6cb173dd6d61e906253939e8ee'),
                          ('accents.rs','fuzzy/accents.rs','10b25675e63e7c33b4bb75fb63f4566af3b0832f')]:
    assert blob(PROOF/pre)==expected
    with (ROOT/post).open('xb') as f:f.write((PROOF/pre).read_bytes())
