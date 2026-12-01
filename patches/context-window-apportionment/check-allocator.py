"""Compare old/new Rust functions in isolation on deterministic inert cases."""
from pathlib import Path
import subprocess
import sys
import tempfile

def extract(path, name):
    source = Path(path).read_text()
    a = source.index("fn allocate(")
    b = source.index("\n/// Segments", a)
    return source[a:b].replace("fn allocate(", f"fn {name}(", 1)

before, after = sys.argv[1:]
program = extract(before, "old") + "\n" + extract(after, "new") + r"""
fn verify(values: &[f64], total: usize) {
    let whole: f64 = values.iter().copied().sum();
    assert_eq!(old(values,total),new(values.iter().copied(),whole,total),
               "values={values:?}, total={total}");
}
fn main() {
    let mut cases = 0;
    for n in 0..7 {
        for mask in 0..4usize.pow(n as u32) {
            let values: Vec<_> = (0..n).map(|i| ((mask >> (2*i))&3) as f64).collect();
            for total in [0,1,2,3,7,200] {
                verify(&values,total);
                cases+=1;
            }
        }
    }
    for values in [
        vec![1e300,1e-300,1e-200,1.],
        vec![f64::MAX, f64::MAX, 1.],
        vec![f64::INFINITY, 0., 2.],
        vec![f64::NAN, 1., 2.],
        vec![-0.0, 0.0],
        vec![1.;200],
        vec![1.;201],
        vec![1.;1027],
    ] {
        verify(&values,200);
        cases+=1;
    }
    println!("{cases} equal allocations");
}
"""
with tempfile.TemporaryDirectory() as directory:
    scratch = Path(directory)
    src = scratch / "compare.rs"
    src.write_text(program)
    binary = scratch / "compare"
    subprocess.run(["rustc", "-O", "--edition=2024", src, "-o", binary], check=True)
    subprocess.run([binary], check=True)
