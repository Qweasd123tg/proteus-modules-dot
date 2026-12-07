# P5 / PR13: opt-in logical read path guard example

New named sample uses the public JS Hook/v8 SDK and only looks at the
configured exact logical path in read_file arguments. It can be placed
after a separate argument rewriting hook. Core's ordinary access decision
and tool behavior are unchanged, and the example is not installed by
default. It is **not** filesystem isolation, a symlink guard, or a
substitute for host permission enforcement.

Apply the patch after the exact Core source replay at be97b2d7. A native
real-Node Core test uses only public/guarded synthetic files, one actual
rewriting hook, the named guard, and ordinary read_file. The public read
works; the rewritten guarded read is blocked, attributed correctly, and
cold history stays consistent. Existing rewrite/provenance and command
veto controls also pass. See three named tests in native.log and exact
source/runtime receipt in inputs.json. No special new permissions, P4,
native graphical integration, or complete PR13 acceptance.
