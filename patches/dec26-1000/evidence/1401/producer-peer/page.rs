use proteus_extension::{Value,ValueExt};
use proteus_extension::ui::{Node,SharedDiff,diff_owned};
use std::{sync::Arc,rc::Rc};
use crate::header::{FileHeader,file_header,diff_info};
const FILES:usize=40;
const BYTES:usize=4*1024*1024;
fn encoded_bytes(v:&impl serde::Serialize,left:usize)->Option<usize>{let n=serde_json::to_vec(v).ok()?.len();(n<=left).then_some(n)}
// Reserve the same framing and escaped header for loading and ready rows.
fn fit_header(left: usize, header: &FileHeader<'_>) -> Option<usize> {
    let left = left.checked_sub(32)?;
    Some(left - encoded_bytes(header, left)?)
}

fn fit_diff(left: usize, entry: &Value, diff: &WorkingDiff) -> Option<usize> {
    let left = fit_header(left, &diff_info(diff.data(), Some(entry)))?;
    Some(left - diff.encoded_patch_bytes(left)?)
}


pub struct WorkingDiff(Arc<Value>);
impl WorkingDiff {
 fn data(&self)->&Value{&self.0}
 fn patch_for_view(&self)->Option<Arc<Value>>{Some(Arc::clone(&self.0))}
 fn encoded_patch_bytes(&self,left:usize)->Option<usize>{encoded_bytes(&self.0.opt_str("patch").unwrap_or(""),left)}
}
struct Part{diff:Rc<WorkingDiff>, remaining:usize}
#[derive(Default)]pub struct Page{start:usize,parts:Vec<Part>}
impl Page {
 fn boundary(&self,total:usize)->usize{(self.start+FILES).min(total)}
 pub fn push(&mut self,entry:&Value,reply:Arc<Value>)->bool {let diff=Rc::new(WorkingDiff(reply));if self.parts.len()>=FILES{return false}let Some(remaining)=fit_diff(self.remaining(),entry,&diff)else{return false};self.parts.push(Part{diff,remaining});true}
 pub fn pair(&self,entries:&[Value],ready:bool)->(Vec<u8>,Option<Vec<u8>>){let a=serde_json::to_vec(&self.content(entries,ready)).unwrap();let b=self.shared_content(entries,ready).map(|x|serde_json::to_vec(&x).unwrap());(a,b)}
 pub fn count(&self)->usize{self.parts.len()}
    fn remaining(&self) -> usize {
        self.parts.last().map_or(BYTES, |part| part.remaining)
    }
    fn files(&self, entries: &[Value], ready: bool) -> Vec<Value> {
        let mut files = Vec::with_capacity(self.parts.len());
        for (entry, part) in entries[self.start..].iter().zip(&self.parts) {
            files.push(diff_info(part.diff.data(), Some(entry)).into());
        }
        if !ready {
            // File headers are useful before the text arrives. The same IDs
            // and paths survive subsequent redraws, including folded cards.
            let mut left = self.remaining();
            for entry in &entries[self.start + self.parts.len()..self.boundary(entries.len())] {
                let loading = file_header(entry.str("path"), entry, Some("Загрузка…"));
                let Some(remaining) = fit_header(left, &loading) else {
                    break;
                };
                left = remaining;
                files.push(loading.into());
            }
        }
        files
    }
    fn patch_capacity(&self) -> usize {
        self.parts
            .iter()
            .map(|part| part.diff.data().str("patch").len() + 1)
            .sum()
    }
    fn content(&self, entries: &[Value], ready: bool) -> Value {
        let mut patch = String::with_capacity(self.patch_capacity());
        for part in &self.parts {
            if let Some(source) = part.diff.data().opt_str("patch") {
                patch.push_str(source);
                if !patch.ends_with('\n') {
                    patch.push('\n');
                }
            }
        }
        diff_owned(&format!("changes-{}", self.start), patch)
            .with("files", Value::Array(self.files(entries, ready)))
    }
    fn shared_content(&self, entries: &[Value], ready: bool) -> Option<SharedDiff> {
        // Don't build extra sharing machinery for small pages.
        if self.patch_capacity() < 128 * 1024 {
            return None;
        }
        let parts = self
            .parts
            .iter()
            .filter(|part| part.diff.data().opt_str("patch").is_some())
            .map(|part| part.diff.patch_for_view())
            .collect::<Option<Vec<_>>>()?;
        // A page change still gets a fresh viewport; progressive reads
        // in the same page retain the existing widget ID.
        Some(SharedDiff::new(
            format!("changes-{}", self.start),
            parts,
            self.files(entries, ready),
        ))
    }}
