use std::{future::{Future,pending},pin::Pin,sync::Arc,task::{Context,Poll,Waker},hint::black_box};
struct ContextProbe { task:Arc<str>, user_input:Arc<str>, agent_control:Arc<str>, used:Arc<str> }
async fn current(ctx:ContextProbe){
 drop(ctx.task); let used=ctx.used;
 black_box(used);
 pending::<()>().await;
}
async fn explicit_drop(ctx:ContextProbe){
 drop(ctx.task); drop(ctx.user_input); drop(ctx.agent_control); let used=ctx.used;
 black_box(used);
 pending::<()>().await;
}
fn check(new:bool){
 let task:Arc<str>="task".into();let user_input:Arc<str>="user".into();let agent_control:Arc<str>="control".into();let used:Arc<str>="used".into();
 let c=ContextProbe{task:task.clone(),user_input:user_input.clone(),agent_control:agent_control.clone(),used:used.clone()};
 let mut f:Pin<Box<dyn Future<Output=()>>> = if new{Box::pin(explicit_drop(c))}else{Box::pin(current(c))};
 let cx=&mut Context::from_waker(Waker::noop());assert_eq!(f.as_mut().poll(cx),Poll::Pending);
 println!("new={new} pending counts task={} user_input={} agent_control={} used={}", Arc::strong_count(&task),Arc::strong_count(&user_input),Arc::strong_count(&agent_control),Arc::strong_count(&used));
 if new{assert_eq!((Arc::strong_count(&user_input),Arc::strong_count(&agent_control)),(1,1));}else{assert_eq!((Arc::strong_count(&user_input),Arc::strong_count(&agent_control)),(2,2));}
 drop(f);assert_eq!((Arc::strong_count(&user_input),Arc::strong_count(&agent_control)),(1,1));
}
fn main(){check(false);check(true);}
