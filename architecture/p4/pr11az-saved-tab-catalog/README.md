# P4 / PR11az: Restore the saved address and one catalog row

This native witness uses the real stock session descriptor on a synthetic
workspace and reads the physically prepared session from a separate Core
process. The old stock directory is gone. The retained public address is
confirmed against an independently captured stock descriptor and the
sealed source locator. The listener never uses that address to open a
file. Existing exact internal scope, bearer and origin checks still apply.

The protected selected `/sessions` response projects only the already
admitted conversation. It does not scan the ordinary catalog or guess a
different session. The read-only test checks the `/resume` response's original
address, the sole catalog row and count, then requests the original message
and its PNG through `/history` and `/image`.

Before recording the prepared receipt, Modules now verifies the ordered
audit without retaining a second vector of records that would immediately
be dropped. It still checks the original row/byte bounds, full fold and
seals; cold open still returns the complete ordered records. No memory
saving was measured in the full product.

Apply [Modules](patches/01-stock-scope-and-audit.patch) after AX Modules
`0b53ec2c435c37a652097be31ff6007b5b59d646` and [Core](patches/02-saved-tab-and-catalog.patch)
after AY Core `56477299c0c47538f81345b04942551ab4a35ff2`. Build the exact two
native libtest artifacts with the coordinated AV/AX/AY dependency overlays.
Use the Core private-conversation feature and the same fixture cfg as AX.
Run [the controller](checks/check-az.py) with its two independently pinned
test executables in an isolated scratch directory.

This is not ordinary CLI admission or activation. The public stock alias
bridge here is test-only, and the proof does not open Desktop or append a
new turn. No user data, general catalog behavior, or provider call is involved.

## Result

Nine native checks passed across JSONL and SQLite, including the two
cold saved-tab checks and the original AW control. The prepared artifacts
and stock oracle remained unchanged. See [native receipt](checks/native-check.json).
