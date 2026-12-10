use std::{hint::black_box, time::Instant};
#[path = "sdk/src/format.rs"]
mod source;

fn next(seed: &mut u64) -> i64 {
    *seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
    (*seed >> 16) as i64 % 9_200_000_000_000
}
fn main() {
    let _ = (source::tokens(None), source::file_icon("src/main.rs"));
    for n in [12, -8, 1000, -1000, 13027, i64::MIN, i64::MAX] {
        println!("{n} {}", source::exact(Some(n)));
    }
    for range in [100, 100_000, 1_000_000_000_000] {
        let now = Instant::now();
        let mut sum = 0;
        let mut seed = 30071995;
        for _ in 0..300_000 {
            let n = (next(&mut seed) % range) * (if seed & 1 == 1 { 1 } else { -1 });
            sum += black_box(source::exact(black_box(Some(n)))).len();
        }
        println!("{range} {sum} {} ", now.elapsed().as_micros());
    }
}
