#![allow(dead_code)]
mod remote;
#[path="old/draft.rs"]mod draft;
#[path="size-submission.rs"]mod submission;
fn main(){println!("{:?}",submission::sizes());}
