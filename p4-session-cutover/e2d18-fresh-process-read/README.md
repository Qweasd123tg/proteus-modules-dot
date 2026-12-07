# P4 / E2d18: Reopen the confirmed small history in a fresh OS process

This packet adds an independent read-only native witness, not production code.
The exact scoped synthetic writer completes two follow-on turns. With those
writer and stock fences closed, a fresh process loads the verified selected
session from disk. The child is supplied its local synthetic configuration,
the selected basename and full UUID, but not the expected history or a
returned write receipt.

This does not test a crash or an interrupted write; it is an orderly writer
close and a separate read process using the test binary, not an installed Core,
Modules worker, or Desktop. It grants no permission to write on restart and
does not change any format, path selection or model behavior.

Apply 0001 to the E2d17 test tree
`24b6a8c4d1e8818425c47e202474370de87b8e3d` for
`6676687d142aff8de5b616001aa7e527255a96b8`. Modules production remains
`8eb4fdb67df8c5b04ba8842dad451f0ee4a9f086`.

The exact fixture binary passed all eight parent tests. For each original
donor (JSONL and SQLite) a distinct child read the exact full state after each
of the two follow-on turns: six and eight messages respectively. The parent
matched the independently authored expected digest and the exact completion
marker from the child; the expected transcript never enters the subprocess.
The parent process itself remains alive. This is not a whole-app restart.
