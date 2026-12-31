from pathlib import Path
d=Path('<PHASE_ROOT>/tui-open-attention-next');sparse=Path('<PHASE_ROOT>/tui-open-ranking-next')
a=(d/'linked.rs').read_text()
i=a.index('        let count=ids.len().max(1);')
j=a.index('    });\n}',i)
a=a[:i]+'''        let count=ids.len().max(1);
        let slow_loops=(500000/count).max(5);
        let fast_loops=if mode=="idle" {(15000000/count).max(50)}else{slow_loops};
        let bench=|f:fn(&State,&SessionID)->Option<Attention>,loops:usize| {
            let a=sched();let wall=Instant::now();for _ in 0..loops{for &id in &ids{black_box(f(black_box(s),black_box(id)));}}
            let divisor=(loops*count) as f64;
            ((sched()-a) as f64/divisor,wall.elapsed().as_nanos()as f64/divisor)
        };
        for round in 0..9{
            let (a,b,c)=if round%2==0{(bench(old,slow_loops),bench(new,fast_loops),bench(old,slow_loops))}else{let b=bench(new,fast_loops);(bench(old,slow_loops),b,bench(old,slow_loops))};
            println!("{n},{shape},{mode},{round},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4}",a.0,b.0,c.0,a.1,b.1,c.1);
        }
'''+a[j:]
a=a.replace('fn main(){','pub fn main(){',1)
old='''    for n in [10,50,1000,50000]{
     for mode in ["idle","global","last","mixed"]{phase(&rt,n,"root",mode);}
    }
    for mode in ["idle","first","mixed"]{phase(&rt,5000,"child",mode);}'''
new='''    for n in [10,50,1000,50000]{
     phase(&rt,n,"root","idle");
     if n<=50 {for mode in ["global","last","mixed"]{phase(&rt,n,"root",mode);}}
    }
    phase(&rt,5000,"child","mixed");'''
assert old in a;a=a.replace(old,new,1)
b=(sparse/'linked-pending-debug.rs').read_text().replace('fn main(){','pub fn main(){',1)
# This is real optimized Store, not named "debug" now. Repeat 9 brackets for controls.
b=b.replace('for k in 0..7 {','for k in 0..9 {')
# Add wall and precise CPU paired measures; adjust ordinary sizes to capture long enough.
b=b.replace('let iterations=if n<=100 {1500} else if n<=1000{100}else if n<=10000{8}else{1};','let iterations=if n<=100 {4000} else if n<=1000{200}else if n<=10000{30}else{3};')
b=b.replace('let timed=|is_new:bool|->u64 {\n        let begin=sched();','let timed=|is_new:bool|->(u64,u64) {\n        let begin=sched();let wall=Instant::now();')
b=b.replace('(sched()-begin)/iterations as u64\n      };','((sched()-begin)/iterations as u64, (wall.elapsed().as_nanos()/iterations as u128)as u64)\n      };')
b=b.replace('println!("{n},{mixed},{query},{overlap},{asks},{k},{a},{b},{a2}");','println!("{n},{mixed},{query},{overlap},{asks},{k},{},{},{},{},{},{}",a.0,b.0,a2.0,a.1,b.1,a2.1);')
(d/'combined.rs').write_text('mod attention {\n'+a+'\n}\nmod sparse {\n'+b+'\n}\nfn main(){match std::env::args().nth(1).as_deref(){Some("attention")=>attention::main(),Some("sparse")=>sparse::main(),_=>panic!("mode")}}\n')
build=(d/'build-linked.py').read_text().replace("str(d/'linked'),str(d/'linked.rs')","str(d/'combined'),str(d/'combined.rs')")
(d/'build-combined.py').write_text(build)
