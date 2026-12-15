from pathlib import Path
import hashlib,sys
root=Path(sys.argv[2])  # directory containing cases/
v=sys.argv[1]; case=root/'cases'/v; out=root/f'e-{v}'
(out/'runtime').mkdir(exist_ok=True,parents=True)
def block(s,opening):
 i=s.index(opening);j=s.index('{',i)+1;level=1
 while level:
  level+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[i:j]
base=case/'src/ui/extensions/declarative/runtime'
command=(base/'commands.rs').read_text()
src=command.split('\n#[cfg(test)]\nmod tests {',1)[0]
scope=(base/'scopes.rs').read_text()
helpers=block(scope,'impl Attached {')+'\nimpl Runtime {\n'
h=block(scope,'pub(in crate::ui::extensions::declarative) fn host_for')
# Only visibility narrows to the synthetic fixture module; body is exact.
helpers+=h.replace('pub(in crate::ui::extensions::declarative)','pub(super)',1)+'\n}\n'
cmd=block(src,'impl Runtime {')
assert 'this.generation != request.generation' in cmd and 'route.map_or(request.context, |(context, _)| context)' in cmd
(out/'commands.rs').write_text(src.replace('    fn route(', '    pub(super) fn route(')+"""
pub(super) fn fixture_route(runtime: &Runtime, context: &str, view: Option<&str>) -> Option<(String, Host)> {
    Setting { bytes:0, generation:0, context:context.into(), view:view.map(str::to_owned), id:String::new(),
       session:PathBuf::default(), setting:SessionSetting{id:String::new(),value:serde_json::Value::Null} }.route(runtime)
}
""")
(out/'main.rs').write_text(Path('host.rs').read_text().replace('__HOST_ROUTE__',helpers))
(out/'matrix.rs').write_text(Path('matrix.rs').read_text())
print(v,'actual route sha',hashlib.sha256(block(src,'impl Setting {').encode()).hexdigest(),
      'unchanged acceptance/dispatch source sha',hashlib.sha256(cmd.encode()).hexdigest())
