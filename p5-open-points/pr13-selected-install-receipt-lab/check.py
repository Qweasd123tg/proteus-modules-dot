"""Run small Rust tests and compile-fail controls; no Cargo or workspace writes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(__file__).with_name("receipt.rs").resolve()
rustc = sys.argv[1] if len(sys.argv) > 1 else "rustc"
prefix = f"#[path = {json.dumps(str(source))}]\nmod receipt;\n"
prefix += """
use receipt::{Receipt, admission::{Binding, SelectedInstall, reconcile}};

fn profile_bytes() -> Receipt {
    Receipt {
        scope: [1; 16],
        installation: [2; 16],
        export: [3; 16],
        generation: std::num::NonZeroU64::MIN,
        launch_digest: [4; 32],
    }
}
"""
cases = [
    (
        "ordinary-data-constructible",
        "fn main() { let _ = profile_bytes(); }",
        None,
    ),
    (
        "raw-profile-cannot-enter-managed-reconcile",
        "fn main() { let row = profile_bytes(); let _ = reconcile(&row, Some(&row)); }",
        "E0308",
    ),
    (
        "caller-cannot-select-an-install",
        "fn main() { let row = profile_bytes(); let _ = SelectedInstall { current: receipt::admission::Current::Active(row) }; }",
        "E0603",
    ),
    (
        "caller-cannot-mint-a-binding",
        "fn main() { let row = profile_bytes(); let _ = Binding { active: &row }; }",
        "E0451",
    ),
    (
        "binding-cannot-outlive-verified-selection",
        """fn binding(live: SelectedInstall) -> Binding<'static> {
               reconcile(&live, Some(&profile_bytes())).ok().unwrap()
           }
           fn main() {}""",
        "E0515",
    ),
]

with tempfile.TemporaryDirectory(prefix="p5-install-receipt-boundary-") as temp:
    temp = Path(temp)
    subprocess.run(
        [rustc, "--edition=2024", "--test", str(source), "-o", str(temp / "unit")],
        check=True,
    )
    subprocess.run([str(temp / "unit")], check=True)
    for name, snippet, expected in cases:
        fixture = temp / "boundary.rs"
        fixture.write_text(prefix + snippet, encoding="utf-8")
        result = subprocess.run(
            [
                rustc, "--edition=2024", "--error-format=json", "--emit=metadata",
                str(fixture), "-o", str(temp / "boundary.rmeta"),
            ],
            capture_output=True,
            text=True,
        )
        seen = {
            d["code"]["code"]
            for line in result.stderr.splitlines()
            if line
            for d in [json.loads(line)]
            if d.get("level") == "error" and d.get("code")
        }
        assert (result.returncode == 0 and not seen) if expected is None else (
            result.returncode != 0 and seen == {expected}
        ), (name, result.returncode, result.stderr)
        print(f"{name}: {expected or 'compiles'}")
