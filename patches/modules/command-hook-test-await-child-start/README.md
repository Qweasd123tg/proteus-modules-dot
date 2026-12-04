# Modules: cancel a real command hook, not a timer

Applies to `Proteus-harness/Proteus-modules@231864e1a9cf40cbe5bd71bad7652b44d441b24f` and the exact B135 Modules queue. Changes only two test/fixture files. The test invokes the actual pinned Node hook SDK and real child command, unchanged. The old 40 ms abort could predate child startup under load, and the extra 300 ms after rejection was unconditional. The new fixture acknowledges consuming the hook input by creating an empty PID-named file; after bounded admission polling (5 s failure guard) the test cancels, checks that the command is no longer alive and that the side effect is absent. No platform time threshold is an assertion about speed.

- Linux Node 24.22.3; all 5 Core SDK source bytes match `sdk-pin.json`; package CLI `PROTEUS_HOOK_SDK_ROOT=/path/to/core/examples/modules/hook-process node --test tests/*.test.mjs` from the package dir, 33/33 before and after, no skips.
- Targeted `--test-name-pattern='parent cancellation'`, ten interleaved A/B pairs; median test duration 369.32 → 112.63 ms, ranges 361–441 / 90–168 ms. Individual medians do not establish CI wall speed or runtime performance.
- Negative controls in disposable, separately pinned SDK copies: ignoring cancellation still writes the late marker and fails ENOENT; rejecting immediately without killing the child fails ESRCH. No mutated SDK or pin appears in the patch.
- Both clean owner index and forward exact B135 Modules queue accept `git apply --cached --check`. No full workspace CI, no Desktop, no Portable or hardware FPS run.

Применение: git am 0001-command-hook-test-await-child-start.patch
База: 231864e1a9cf40cbe5bd71bad7652b44d441b24f
Коммит: 2f12b076b34232ce9071a6f1884b72c5499b896c
Дерево: f1274055034e68e6eaf3e98c185ef560a47c3706
Компонент комплекта: modules
